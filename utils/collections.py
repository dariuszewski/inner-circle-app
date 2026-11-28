from fastapi import HTTPException, status
from fastapi.concurrency import asynccontextmanager
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models import Collection, Media, UserCollection, UserCollectionRole
from storage import get_storage
from utils.logging_config import logger


async def bulk_delete_blobs_from_storage(
    blob_names: list[str],
    bucket: str = settings.storage_bucket_collections,
) -> None:
    if not blob_names:
        return

    try:
        async with asynccontextmanager(get_storage)() as s3:
            result = await s3.delete_objects(
                Bucket=bucket,
                Delete={"Objects": [{"Key": name} for name in blob_names]},
            )
        errors = result.get("Errors", [])
        if errors:
            raise RuntimeError(f"Failed to delete storage objects: {errors}")
    except Exception:
        logger.exception("Background blob deletion failed for keys: %s", blob_names)
        raise


async def _is_collection_orphan(
    collection_id: int,
    db: AsyncSession,
    user_id: int,
) -> bool:
    other_members_count = (
        await db.execute(
            select(func.count(UserCollection.user_id)).where(
                UserCollection.collection_id == collection_id,
                UserCollection.user_id != user_id,
            )
        )
    ).scalar_one()
    is_orphan = other_members_count == 0
    return is_orphan


async def _has_collection_moderators(
    collection_id: int,
    db: AsyncSession,
    user_id: int,
) -> bool:
    # check if the collection has any moderators
    moderator_count = (
        await db.execute(
            select(func.count(UserCollection.user_id)).where(
                UserCollection.collection_id == collection_id,
                UserCollection.user_role == UserCollectionRole.MODERATOR,
                UserCollection.user_id != user_id,
            )
        )
    ).scalar_one()
    has_moderators = moderator_count > 0
    return has_moderators


async def _leave_collection(
    collection_id: int,
    db: AsyncSession,
    user_id: int,
    keep_media: bool = True,
) -> list[str]:
    """
    Leaving a collection requires performing several checks and actions:
    - If it is the last member of the collection, the collection will be deleted.
    - If after the deletion there will be no mods left, promote a remaining member.
    """
    is_orphan = await _is_collection_orphan(collection_id, db, user_id)
    has_moderators = await _has_collection_moderators(collection_id, db, user_id)

    if not has_moderators and not is_orphan:
        stmt = (
            select(UserCollection)
            .where(
                UserCollection.collection_id == collection_id,
                UserCollection.user_id != user_id,
            )
            .order_by(UserCollection.user_id)
            .limit(1)
        )
        new_moderator = await db.scalar(stmt)
        if new_moderator is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Collection membership changed; please try again.",
            )
        new_moderator.user_role = UserCollectionRole.MODERATOR

    blob_names: list[str] = []
    if is_orphan or not keep_media:
        media_stmt = select(Media).where(Media.collection_id == collection_id)
        if not is_orphan:
            media_stmt = media_stmt.where(Media.uploaded_by_id == user_id)

        media_items = (await db.scalars(media_stmt)).all()
        blob_names = [
            f"{collection_id}/{media_item.file_path}" for media_item in media_items
        ]
        for media_item in media_items:
            await db.delete(media_item)

    if is_orphan:
        collection = await db.get(Collection, collection_id)
        if collection is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Collection not found or access denied.",
            )
        await db.delete(collection)

    return blob_names

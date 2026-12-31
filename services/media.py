import pathlib
from io import BytesIO
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from aiobotocore.client import AioBaseClient
from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models import (
    Comment,
    Media,
    MediaType,
    Reaction,
    UserCollection,
)
from schemas import CommentCreate, ReactionCreate
from services.access import (
    require_collection_member,
    require_media_access,
    require_media_delete_access,
)
from services.exceptions import (
    CommentAccessDeniedError,
    FileTooLargeError,
    MediaAccessDeniedError,
    ReactionAccessDeniedError,
    StorageLimitExceededError,
    StorageOperationError,
)
from utils.logging_config import logger
from utils.media import get_media_type, get_upload_file_size


async def comment_media(
    db: AsyncSession,
    media_id: int,
    current_user_id: int,
    data: CommentCreate,
) -> Comment:
    await require_media_access(
        db=db,
        media_id=media_id,
        current_user_id=current_user_id,
    )

    comment = Comment(
        media_id=media_id,
        author_id=current_user_id,
        content=data.content,
    )
    db.add(comment)
    await db.commit()
    return comment


async def delete_comment(
    db: AsyncSession,
    comment_id: int,
    current_user_id: int,
) -> None:
    comment = await db.scalar(
        select(Comment)
        .join(Media, Media.id == Comment.media_id)
        .join(UserCollection, UserCollection.collection_id == Media.collection_id)
        .where(
            Comment.id == comment_id,
            Comment.author_id == current_user_id,
            UserCollection.user_id == current_user_id,
        )
    )
    if comment is None:
        raise CommentAccessDeniedError(comment_id, current_user_id)

    await db.delete(comment)
    await db.commit()


async def react_to_media(
    db: AsyncSession,
    media_id: int,
    current_user_id: int,
    data: ReactionCreate,
) -> Reaction:
    await require_media_access(
        db=db,
        media_id=media_id,
        current_user_id=current_user_id,
    )

    reaction = Reaction(
        media_id=media_id,
        user_id=current_user_id,
        type=data.type,
    )
    db.add(reaction)
    await db.commit()
    return reaction


async def remove_reaction(
    db: AsyncSession,
    media_id: int,
    current_user_id: int,
) -> None:
    reaction = await db.scalar(
        select(Reaction)
        .join(Media, Media.id == Reaction.media_id)
        .join(UserCollection, UserCollection.collection_id == Media.collection_id)
        .where(
            Reaction.media_id == media_id,
            Reaction.user_id == current_user_id,
            UserCollection.user_id == current_user_id,
        )
    )
    if reaction is None:
        raise ReactionAccessDeniedError(media_id, current_user_id)

    await db.delete(reaction)
    await db.commit()


async def bulk_prepare_download(
    db: AsyncSession,
    s3: AioBaseClient,
    media_ids: list[int],
    current_user_id: int,
) -> bytes:

    eligible = []
    for media_id in media_ids:
        try:
            await require_media_access(
                db=db,
                media_id=media_id,
                current_user_id=current_user_id,
            )
            eligible.append(media_id)
        except MediaAccessDeniedError:
            continue

    query = select(Media.file_path, Media.collection_id).where(Media.id.in_(eligible))
    result = (await db.execute(query)).all()
    blob_names = [f"{collection_id}/{file_path}" for file_path, collection_id in result]

    archive = BytesIO()
    with ZipFile(archive, "w", ZIP_DEFLATED) as zip_file:
        for blob_name in blob_names:
            try:
                response = await s3.get_object(
                    Bucket=settings.storage_bucket_collections,
                    Key=blob_name,
                )
                content = await response["Body"].read()
                zip_file.writestr(blob_name.split("/", 1)[1], content)
            except Exception:
                logger.error(
                    "Failed to include media %s in bulk download",
                    blob_name,
                    exc_info=True,
                )

    return archive.getvalue()


async def bulk_delete_media_and_list_blobs(
    db: AsyncSession,
    media_ids: list[int],
    current_user_id: int,
) -> list[str]:

    to_delete = []
    for media_id in set(media_ids):
        try:
            item = await require_media_delete_access(
                db=db,
                media_id=media_id,
                current_user_id=current_user_id,
            )
            to_delete.append(item)
        except MediaAccessDeniedError:
            continue

    blob_names = [f"{media.collection_id}/{media.file_path}" for media in to_delete]

    for item in to_delete:
        await db.delete(item)

    await db.commit()

    return blob_names


async def delete_media_item(
    db: AsyncSession,
    s3: AioBaseClient,
    media_id: int,
    current_user_id: int,
) -> None:
    media = await require_media_delete_access(
        db=db,
        media_id=media_id,
        current_user_id=current_user_id,
    )

    try:
        await s3.delete_object(
            Bucket=settings.storage_bucket_collections,
            Key=f"{media.collection_id}/{media.file_path}",
        )
        if media.media_type in (MediaType.IMAGE, MediaType.PDF, MediaType.VIDEO):
            await s3.delete_object(
                Bucket=settings.storage_bucket_thumbnails,
                Key=f"{media.collection_id}/{media.file_path}",
            )
    except Exception as exc:
        raise StorageOperationError(str(exc)) from exc

    await db.delete(media)
    await db.commit()


async def upload_media_items(
    collection_id: int,
    files: list[UploadFile],
    current_user_id: int,
    s3: AioBaseClient,
    db: AsyncSession,
) -> list[tuple[Media, UploadFile]]:

    await require_collection_member(
        db=db,
        collection_id=collection_id,
        current_user_id=current_user_id,
    )

    file_sizes = []
    for file in files:
        file_size = file.size
        if file_size is None:
            file_size = await get_upload_file_size(file)
        if file_size > settings.max_upload_size_bytes:
            raise FileTooLargeError(
                file_size,
                settings.max_upload_size_bytes,
            )
        file_sizes.append(file_size)

    current_storage: int = await db.scalar(
        select(func.coalesce(func.sum(Media.file_size), 0)).where(
            Media.uploaded_by_id == current_user_id
        )
    )
    if current_storage is None:
        current_storage = 0
    requested_storage = sum(file_sizes) or 0
    if current_storage + requested_storage > settings.max_data_storage_per_user_bytes:
        raise StorageLimitExceededError(
            current_storage=current_storage,
            requested_storage=requested_storage,
            max_storage=settings.max_data_storage_per_user_bytes,
        )

    media_objs = []
    for file, file_size in zip(files, file_sizes, strict=True):
        media_type = await get_media_type(file.content_type)

        extension = pathlib.Path(file.filename or "").suffix.lower()
        file_name = f"{uuid4()}{extension}"

        try:
            blob_name = f"{collection_id}/{file_name}"
            await s3.put_object(
                Bucket=settings.storage_bucket_collections,
                Key=blob_name,
                Body=await file.read(),
                ContentType=file.content_type,
            )
            media_obj = Media(
                collection_id=collection_id,
                file_path=file_name,
                file_size=file_size,
                media_type=media_type,
                uploaded_by_id=current_user_id,
            )
            db.add(media_obj)
            await db.commit()
            await db.refresh(media_obj, attribute_names=["uploaded_by"])
            media_item = (media_obj, file)
            media_objs.append(media_item)
        except Exception as exc:
            # silent failure, continue with next file
            logger.error(
                "Failed to upload file %s: %s", file_name, str(exc), exc_info=True
            )
            continue

    return media_objs

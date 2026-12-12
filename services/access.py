from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Media, UserCollection, UserCollectionRole
from services.exceptions import CollectionAccessDeniedError, MediaAccessDeniedError


async def require_collection_member(
    db: AsyncSession,
    collection_id: int,
    current_user_id: int,
) -> UserCollection:
    membership = await db.get(UserCollection, (current_user_id, collection_id))
    if membership is None:
        raise CollectionAccessDeniedError(collection_id, current_user_id)
    return membership


async def require_collection_moderator(
    db: AsyncSession,
    collection_id: int,
    current_user_id: int,
) -> UserCollection:
    membership = await require_collection_member(
        db=db,
        collection_id=collection_id,
        current_user_id=current_user_id,
    )
    if membership.user_role != UserCollectionRole.MODERATOR:
        raise CollectionAccessDeniedError(collection_id, current_user_id)
    return membership


async def require_media_access(
    db: AsyncSession,
    media_id: int,
    current_user_id: int,
) -> Media:
    media = await db.scalar(
        select(Media)
        .join(UserCollection, UserCollection.collection_id == Media.collection_id)
        .where(
            Media.id == media_id,
            UserCollection.user_id == current_user_id,
        )
    )
    if media is None:
        raise MediaAccessDeniedError(media_id, current_user_id)
    return media


async def require_media_delete_access(
    db: AsyncSession,
    media_id: int,
    current_user_id: int,
) -> Media:
    media = await db.scalar(
        select(Media)
        .join(UserCollection, UserCollection.collection_id == Media.collection_id)
        .where(
            Media.id == media_id,
            UserCollection.user_id == current_user_id,
            or_(
                Media.uploaded_by_id == current_user_id,
                UserCollection.user_role == UserCollectionRole.MODERATOR,
            ),
        )
    )
    if media is None:
        raise MediaAccessDeniedError(media_id, current_user_id)
    return media

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from models import (
    Collection,
    CollectionInvitation,
    Media,
    UserCollection,
    UserCollectionRole,
)
from schemas import CollectionCreate, CollectionUpdate
from services.access import require_collection_member, require_collection_moderator
from services.chat import anonymize_group_messages
from services.exceptions import (
    CollectionAccessDeniedError,
    CollectionMembershipChangedError,
    CollectionNotFoundError,
    InvalidCollectionCoverError,
    InvalidCollectionInvitationError,
)
from utils.invitations import generate_invitation_token, hash_invitation_token


async def create_collection(
    db: AsyncSession,
    data: CollectionCreate,
    created_by_id: int,
) -> Collection:
    new_collection = Collection(
        name=data.name,
        description=data.description,
        created_by_id=created_by_id,
    )
    db.add(new_collection)
    await db.flush()

    user_collection = UserCollection(
        collection_id=new_collection.id,
        user_id=created_by_id,
        user_role=UserCollectionRole.MODERATOR,
    )
    db.add(user_collection)
    await db.commit()
    await db.refresh(new_collection)

    return new_collection


async def update_collection(
    db: AsyncSession,
    collection_id: int,
    current_user_id: int,
    data: CollectionUpdate,
) -> Collection:
    collection = await db.scalar(
        select(Collection)
        .where(Collection.id == collection_id)
        .options(selectinload(Collection.cover_image).selectinload(Media.uploaded_by))
    )
    if collection is None:
        raise CollectionNotFoundError(collection_id)

    await require_collection_moderator(
        db=db,
        collection_id=collection_id,
        current_user_id=current_user_id,
    )

    if data.cover_image_id is not None:
        cover_exists = await db.scalar(
            select(Media.id).where(
                Media.id == data.cover_image_id,
                Media.collection_id == collection_id,
            )
        )
        if cover_exists is None:
            raise InvalidCollectionCoverError(data.cover_image_id, collection_id)

    collection.name = data.name or collection.name
    if "description" in data.model_fields_set:
        collection.description = data.description
    if "cover_image_id" in data.model_fields_set:
        collection.cover_image_id = data.cover_image_id
    await db.commit()
    await db.refresh(
        collection,
        attribute_names=["cover_image"],
    )
    return collection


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


async def leave_collection_and_list_blob_names(
    collection_id: int,
    db: AsyncSession,
    current_user_id: int,
    keep_media: bool = True,
    commit: bool = True,
) -> list[str]:
    """
    Leaving a collection requires performing several checks and actions:
    - If it is the last member of the collection, the collection will be deleted.
    - If after the deletion there will be no mods left, promote a remaining member.
    """
    collection = await db.scalar(
        select(Collection)
        .where(Collection.id == collection_id)
        .with_for_update()  # pessimistic lock to prevent the race when leaving
    )
    if collection is None:
        raise CollectionNotFoundError(collection_id)

    stmt = select(UserCollection).where(
        UserCollection.collection_id == collection_id,
        UserCollection.user_id == current_user_id,
    )
    result = await db.execute(stmt)
    user_collection = result.scalar_one_or_none()

    if user_collection is None:
        raise CollectionAccessDeniedError(collection_id, current_user_id)

    is_orphan = await _is_collection_orphan(collection_id, db, current_user_id)
    has_moderators = await _has_collection_moderators(
        collection_id, db, current_user_id
    )

    if not has_moderators and not is_orphan:
        stmt = (
            select(UserCollection)
            .where(
                UserCollection.collection_id == collection_id,
                UserCollection.user_id != current_user_id,
            )
            .order_by(UserCollection.user_id)
            .limit(1)
        )
        new_moderator = await db.scalar(stmt)
        if new_moderator is None:
            raise CollectionMembershipChangedError(
                collection_id
            )  # this should not happen due to the pessimistic lock
        new_moderator.user_role = UserCollectionRole.MODERATOR

    blob_names: list[str] = []
    if is_orphan or not keep_media:
        if is_orphan and collection.cover_image_id is not None:
            collection.cover_image_id = None
            await db.flush()

        media_stmt = select(Media).where(Media.collection_id == collection_id)
        if not is_orphan:
            media_stmt = media_stmt.where(Media.uploaded_by_id == current_user_id)

        media_items = (await db.scalars(media_stmt)).all()
        blob_names = [
            f"{collection_id}/{media_item.file_path}" for media_item in media_items
        ]
        for media_item in media_items:
            await db.delete(media_item)

    if is_orphan:
        await db.delete(collection)

    # Delete the user's membership from the collection
    await db.delete(user_collection)
    if not is_orphan:
        await anonymize_group_messages(db, collection_id, current_user_id)
    if commit:
        await db.commit()
    return blob_names


async def delete_collection_and_list_blob_names(
    collection_id: int,
    db: AsyncSession,
    current_user_id: int,
) -> list[str]:
    collection = await db.scalar(
        select(Collection).where(Collection.id == collection_id).with_for_update()
    )
    if collection is None:
        raise CollectionNotFoundError(collection_id)
    if collection.created_by_id != current_user_id:
        raise CollectionAccessDeniedError(collection_id, current_user_id)

    # Retrieve all media items associated with the collection
    media_stmt = select(Media).where(Media.collection_id == collection_id)
    media_items = (await db.scalars(media_stmt)).all()
    blob_names = [f"{collection_id}/{media.file_path}" for media in media_items]

    await db.delete(collection)
    await db.commit()
    return blob_names


async def create_invitation(
    collection_id: int,
    db: AsyncSession,
    current_user_id: int,
) -> str:
    await require_collection_member(
        db=db,
        collection_id=collection_id,
        current_user_id=current_user_id,
    )

    raw_token, token_hash = generate_invitation_token()

    new_invitation = CollectionInvitation(
        collection_id=collection_id,
        token_hash=token_hash,
    )
    db.add(new_invitation)
    await db.commit()
    await db.refresh(new_invitation)
    return raw_token


async def accept_invitation(
    db: AsyncSession,
    current_user_id: int,
    raw_token: str,
) -> None:
    token_hash = hash_invitation_token(raw_token)
    stmt = select(CollectionInvitation).where(
        CollectionInvitation.token_hash == token_hash,
        CollectionInvitation.valid_until > datetime.now(UTC),
    )
    result = await db.execute(stmt)
    invitation = result.scalar_one_or_none()

    if invitation is None:
        raise InvalidCollectionInvitationError()

    collection = await db.scalar(
        select(Collection)
        .where(Collection.id == invitation.collection_id)
        .with_for_update()
    )

    if collection is None:
        raise InvalidCollectionInvitationError()

    existing_membership = await db.get(
        UserCollection, (current_user_id, invitation.collection_id)
    )
    if existing_membership is not None:
        return

    user_collection = UserCollection(
        collection_id=invitation.collection_id,
        user_id=current_user_id,
        user_role=UserCollectionRole.CONTRIBUTOR,
    )
    db.add(user_collection)

    await db.commit()

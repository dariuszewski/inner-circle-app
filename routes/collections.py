from contextlib import asynccontextmanager
from datetime import UTC, datetime
from math import ceil
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from config import settings
from database import get_db
from models import (
    Collection,
    CollectionInvitation,
    Comment,
    Media,
    MediaType,
    Reaction,
    User,
    UserCollection,
    UserCollectionRole,
)
from schemas import (
    CollectionCreate,
    CollectionRetrieve,
    CollectionRetrieveDetailed,
    CollectionUpdate,
    MediaRetrieve,
    PaginatedResponse,
    UserRetrievePrivate,
    UserRetrievePublic,
)
from storage import get_storage
from utils.auth import get_current_user
from utils.invitations import generate_invitation_token, hash_invitation_token
from utils.logging_config import logger
from utils.sorting import CollectionSort, MediaSort

router = APIRouter(
    prefix="/collections",
    tags=["collections"],
)


@router.get("")
async def get_collections(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
    text_query: Annotated[
        str | None, Query(description="Filter collections by name")
    ] = None,
    collection_members: Annotated[
        list[int] | None, Query(description="Filter collections by member ids")
    ] = None,
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    per_page: Annotated[int, Query(ge=1, le=50, description="Items per page")] = 2,
    sort_by: Annotated[
        CollectionSort, Query(description="Sort collections by this field")
    ] = CollectionSort.CREATED_AT_DESC,
    created_at_from: Annotated[
        datetime | None,
        Query(description="Filter collections created from this date"),
    ] = None,
    created_at_to: Annotated[
        datetime | None,
        Query(description="Filter collections created until this date"),
    ] = None,
) -> PaginatedResponse[CollectionRetrieve]:

    stmt = (
        select(
            Collection,
            (
                select(func.count(UserCollection.user_id))
                .where(UserCollection.collection_id == Collection.id)
                .correlate(Collection)
                .scalar_subquery()
            ).label("number_members"),
            (
                select(func.count(Media.id))
                .where(Media.collection_id == Collection.id)
                .correlate(Collection)
                .scalar_subquery()
            ).label("number_items"),
            func.coalesce(
                (
                    select(func.max(Media.uploaded_at))
                    .where(Media.collection_id == Collection.id)
                    .correlate(Collection)
                    .scalar_subquery()
                ),
                Collection.created_at,
            ).label("last_activity"),
        )
        .where(
            Collection.id.in_(
                select(UserCollection.collection_id).where(
                    UserCollection.user_id == current_user.id
                )
            )
        )
        .options(selectinload(Collection.cover_image).selectinload(Media.uploaded_by))
    )

    if text_query:
        stmt = stmt.where(
            or_(
                Collection.name.ilike(f"%{text_query}%"),
                Collection.description.ilike(f"%{text_query}%"),
            )
        )

    if collection_members:
        stmt = stmt.where(
            Collection.id.in_(
                select(UserCollection.collection_id).where(
                    UserCollection.user.has(User.id.in_(collection_members))
                )
            )
        )

    if created_at_from:
        stmt = stmt.where(Collection.created_at >= created_at_from)
    if created_at_to:
        stmt = stmt.where(Collection.created_at <= created_at_to)

    total_items = (
        await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    )

    # sorting
    if sort_by == CollectionSort.CREATED_AT_DESC:
        stmt = stmt.order_by(Collection.created_at.desc(), Collection.id.desc())
    elif sort_by == CollectionSort.CREATED_AT_ASC:
        stmt = stmt.order_by(Collection.created_at.asc(), Collection.id.asc())
    elif sort_by == CollectionSort.LAST_ACTIVITY_DESC:
        stmt = stmt.order_by(desc("last_activity"), Collection.id.desc())
    elif sort_by == CollectionSort.LAST_ACTIVITY_ASC:
        stmt = stmt.order_by("last_activity", Collection.id.asc())
    elif sort_by == CollectionSort.NUMBER_ITEMS_DESC:
        stmt = stmt.order_by(desc("number_items"), Collection.id.desc())
    elif sort_by == CollectionSort.NUMBER_ITEMS_ASC:
        stmt = stmt.order_by("number_items", Collection.id.asc())
    elif sort_by == CollectionSort.NUMBER_MEMBERS_DESC:
        stmt = stmt.order_by(desc("number_members"), Collection.id.desc())
    elif sort_by == CollectionSort.NUMBER_MEMBERS_ASC:
        stmt = stmt.order_by("number_members", Collection.id.asc())
    elif sort_by == CollectionSort.NAME_DESC:
        stmt = stmt.order_by(Collection.name.desc(), Collection.id.desc())
    elif sort_by == CollectionSort.NAME_ASC:
        stmt = stmt.order_by(Collection.name.asc(), Collection.id.asc())
    else:
        stmt = stmt.order_by(Collection.created_at.desc(), Collection.id.desc())

    rows = (await db.execute(stmt.offset((page - 1) * per_page).limit(per_page))).all()

    response = PaginatedResponse[CollectionRetrieve](
        total_items=total_items,
        page=page,
        per_page=per_page,
        total_pages=ceil(total_items / per_page) if total_items else 0,
        items=[
            CollectionRetrieve.model_validate(collection).model_copy(
                update={
                    "number_members": number_members,
                    "number_items": number_items,
                    "last_activity": last_activity,
                }
            )
            for collection, number_members, number_items, last_activity in rows
        ],
    )

    return response


@router.get("/{collection_id}")
async def get_collection(
    collection_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[
        UserRetrievePrivate,
        Depends(get_current_user),
    ],
    page: Annotated[int, Query(ge=1, description="Page number starting from 1")] = 1,
    per_page: Annotated[
        int,
        Query(ge=1, le=50, description="Number of media items per page"),
    ] = 10,
    sort_by: Annotated[
        MediaSort, Query(description="Sort media items by this field")
    ] = MediaSort.UPLOADED_AT_DESC,
    uploaded_at_from: Annotated[
        datetime | None,
        Query(description="Filter media items uploaded from this date"),
    ] = None,
    uploaded_at_to: Annotated[
        datetime | None,
        Query(description="Filter media items uploaded until this date"),
    ] = None,
    media_type: Annotated[
        MediaType | None,
        Query(description="Filter media items by type"),
    ] = None,
    authors: Annotated[
        list[int] | None,
        Query(description="Filter media items by author IDs"),
    ] = None,
) -> CollectionRetrieveDetailed:
    stmt = (
        select(Collection)
        .where(
            Collection.id == collection_id,
            Collection.id.in_(
                select(UserCollection.collection_id).where(
                    UserCollection.user_id == current_user.id
                )
            ),
        )
        .options(
            selectinload(Collection.created_by),
            selectinload(Collection.collection_memberships).selectinload(
                UserCollection.user
            ),
            selectinload(Collection.cover_image).selectinload(Media.uploaded_by),
        )
    )
    result = await db.execute(stmt)
    collection = result.scalar_one_or_none()

    if collection is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Collection not found or access denied.",
        )

    created_by = (
        UserRetrievePublic.model_validate(collection.created_by)
        if collection.created_by
        else None
    )
    members = [
        UserRetrievePublic.model_validate(membership.user)
        for membership in collection.collection_memberships
    ]

    current_user_role = next(
        membership.user_role
        for membership in collection.collection_memberships
        if membership.user_id == current_user.id
    )

    media_stmt = (
        select(
            Media,
            (
                (
                    select(func.count(Reaction.id))
                    .where(Reaction.media_id == Media.id)
                    .correlate(Media)
                    .scalar_subquery()
                )
                + (
                    select(func.count(Comment.id))
                    .where(Comment.media_id == Media.id)
                    .correlate(Media)
                    .scalar_subquery()
                )
            ).label("popularity_score"),
        )
        .where(Media.collection_id == collection_id)
        .options(selectinload(Media.uploaded_by))
    )

    # filters
    if uploaded_at_from:
        media_stmt = media_stmt.where(Media.uploaded_at >= uploaded_at_from)
    if uploaded_at_to:
        media_stmt = media_stmt.where(Media.uploaded_at <= uploaded_at_to)
    if media_type:
        media_stmt = media_stmt.where(Media.media_type == media_type)
    if authors:
        media_stmt = media_stmt.where(Media.uploaded_by_id.in_(authors))

    if sort_by == MediaSort.UPLOADED_AT_DESC:
        media_stmt = media_stmt.order_by(Media.uploaded_at.desc(), Media.id.desc())
    elif sort_by == MediaSort.UPLOADED_AT_ASC:
        media_stmt = media_stmt.order_by(Media.uploaded_at.asc(), Media.id.asc())
    elif sort_by == MediaSort.POPULARITY_DESC:
        media_stmt = media_stmt.order_by(desc("popularity_score"), Media.id.desc())
    elif sort_by == MediaSort.POPULARITY_ASC:
        media_stmt = media_stmt.order_by("popularity_score", Media.id.asc())
    else:
        media_stmt = media_stmt.order_by(Media.uploaded_at.desc(), Media.id.desc())

    media_result = await db.execute(media_stmt)
    media_items = [
        MediaRetrieve.model_validate(media).model_copy(
            update={"popularity_score": score}
        )
        for media, score in media_result.all()
    ]
    paginated_media = PaginatedResponse[MediaRetrieve].from_items(
        media_items,
        page=page,
        per_page=per_page,
    )

    return CollectionRetrieveDetailed(
        id=collection.id,
        name=collection.name,
        description=collection.description,
        created_at=collection.created_at,
        created_by_id=collection.created_by_id,
        created_by=created_by,
        current_user_role=current_user_role,
        cover_image=(
            MediaRetrieve.model_validate(collection.cover_image)
            if collection.cover_image
            else None
        ),
        members_count=len(members),
        members=members,
        media=paginated_media.items,
        total_items=paginated_media.total_items,
        page=paginated_media.page,
        per_page=paginated_media.per_page,
        total_pages=paginated_media.total_pages,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_collection(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
    create_collection: Annotated[CollectionCreate, Body()],
) -> CollectionRetrieve:
    new_collection = Collection(
        name=create_collection.name,
        description=create_collection.description,
        created_by_id=current_user.id,
    )
    db.add(new_collection)
    await db.commit()
    await db.refresh(new_collection)

    # Add the current user as a member of the new collection
    user_collection = UserCollection(
        collection_id=new_collection.id,
        user_id=current_user.id,
        user_role=UserCollectionRole.MODERATOR,
    )
    db.add(user_collection)
    await db.commit()
    await db.refresh(new_collection)

    return CollectionRetrieve.model_validate(new_collection)


@router.put("/{collection_id}")
async def update_collection(
    collection_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
    update_collection: Annotated[CollectionUpdate, Body()],
) -> CollectionRetrieve:
    stmt = (
        select(Collection)
        .join(UserCollection, UserCollection.collection_id == Collection.id)
        .where(
            Collection.id == collection_id,
            UserCollection.user_id == current_user.id,
            UserCollection.user_role == UserCollectionRole.MODERATOR,
        )
        .options(selectinload(Collection.cover_image).selectinload(Media.uploaded_by))
    )
    result = await db.execute(stmt)
    collection = result.scalar_one_or_none()

    if collection is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Collection not found or access denied.",
        )

    if update_collection.cover_image_id is not None:
        cover_exists = await db.scalar(
            select(Media.id).where(
                Media.id == update_collection.cover_image_id,
                Media.collection_id == collection_id,
            )
        )
        if cover_exists is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cover image must belong to this collection.",
            )

    collection.name = update_collection.name or collection.name
    if "description" in update_collection.model_fields_set:
        collection.description = update_collection.description
    collection.cover_image_id = (
        update_collection.cover_image_id or collection.cover_image_id
    )

    await db.commit()
    await db.refresh(collection)

    return CollectionRetrieve.model_validate(collection)


@router.post("/create-invitation/{collection_id}", status_code=status.HTTP_201_CREATED)
async def post_create_invitation(
    collection_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
) -> dict[str, str]:

    stmt = select(UserCollection).where(
        UserCollection.collection_id == collection_id,
        UserCollection.user_id == current_user.id,
    )
    result = await db.execute(stmt)
    user_collection = result.scalar_one_or_none()

    if user_collection is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Collection not found or access denied.",
        )

    raw_token, token_hash = generate_invitation_token()

    new_invitation = CollectionInvitation(
        collection_id=collection_id,
        token_hash=token_hash,
    )
    db.add(new_invitation)
    await db.commit()
    await db.refresh(new_invitation)

    return {"invitation_token": raw_token}


@router.put("/accept-invitation/{token}", status_code=status.HTTP_200_OK)
async def accept_invitation(
    token: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
) -> dict[str, str]:

    token_hash = hash_invitation_token(token)

    stmt = select(CollectionInvitation).where(
        CollectionInvitation.token_hash == token_hash,
        CollectionInvitation.valid_until > datetime.now(UTC),
    )
    result = await db.execute(stmt)
    invitation = result.scalar_one_or_none()

    if invitation is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired invitation token.",
        )

    user_collection = UserCollection(
        collection_id=invitation.collection_id,
        user_id=current_user.id,
        user_role=UserCollectionRole.CONTRIBUTOR,
    )
    db.add(user_collection)

    await db.commit()
    await db.refresh(user_collection)

    return {"message": "Invitation accepted successfully."}


async def bulk_delete_blobs_from_storage(
    blob_names: list[str],
) -> None:
    if not blob_names:
        return

    try:
        async with asynccontextmanager(get_storage)() as s3:
            result = await s3.delete_objects(
                Bucket=settings.storage_bucket_collections,
                Delete={"Objects": [{"Key": name} for name in blob_names]},
            )
        errors = result.get("Errors", [])
        if errors:
            raise RuntimeError(f"Failed to delete storage objects: {errors}")
    except Exception:
        logger.exception("Background blob deletion failed for keys: %s", blob_names)
        raise


@router.delete("/leave-collection/{collection_id}", status_code=status.HTTP_200_OK)
async def leave_collection(
    collection_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    background_tasks: BackgroundTasks,
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
    keep_media: bool = True,
) -> dict[str, str]:
    """
    Leaving a collection requires performing several checks and actions:
    - If it is the last member of the collection, the collection will be deleted.
    - If after the deletion there will be no mods left, promote a remaining member.
    """

    # Check if the user is eligible to perform this action
    stmt = select(UserCollection).where(
        UserCollection.collection_id == collection_id,
        UserCollection.user_id == current_user.id,
    )
    result = await db.execute(stmt)
    user_collection = result.scalar_one_or_none()

    if user_collection is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Collection not found or access denied.",
        )

    # check if the current user is the last member of the collection
    other_members_count = (
        await db.execute(
            select(func.count(UserCollection.user_id)).where(
                UserCollection.collection_id == collection_id,
                UserCollection.user_id != current_user.id,
            )
        )
    ).scalar_one()
    is_orphan = other_members_count == 0

    # check if the collection has any moderators
    moderator_count = (
        await db.execute(
            select(func.count(UserCollection.user_id)).where(
                UserCollection.collection_id == collection_id,
                UserCollection.user_role == UserCollectionRole.MODERATOR,
                UserCollection.user_id != current_user.id,
            )
        )
    ).scalar_one()
    has_moderators = moderator_count > 0

    blob_names: list[str] = []
    if is_orphan or not keep_media:
        media_stmt = select(Media).where(Media.collection_id == collection_id)
        if not is_orphan:
            media_stmt = media_stmt.where(Media.uploaded_by_id == current_user.id)
        media_items = (await db.scalars(media_stmt)).all()
        blob_names = [f"{collection_id}/{media.file_path}" for media in media_items]
        if not is_orphan:
            for media_item in media_items:
                await db.delete(media_item)

    if not has_moderators and not is_orphan:
        stmt = (
            select(UserCollection)
            .where(
                UserCollection.collection_id == collection_id,
                UserCollection.user_id != current_user.id,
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

    await db.delete(user_collection)
    if is_orphan:
        collection = await db.get(Collection, collection_id)
        if collection is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Collection not found or access denied.",
            )
        await db.delete(collection)
    await db.commit()

    if blob_names:
        background_tasks.add_task(bulk_delete_blobs_from_storage, blob_names)

    return {"message": "Successfully left the collection."}


@router.delete("/delete-collection/{collection_id}", status_code=status.HTTP_200_OK)
async def delete_collection(
    collection_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    background_tasks: BackgroundTasks,
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
) -> dict[str, str]:
    collection = await db.get(Collection, collection_id)
    if collection is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Collection not found or access denied.",
        )
    if collection.created_by_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this collection.",
        )
    # Retrieve all media items associated with the collection
    media_stmt = select(Media).where(Media.collection_id == collection_id)
    media_items = (await db.scalars(media_stmt)).all()
    blob_names = [f"{collection_id}/{media.file_path}" for media in media_items]

    if blob_names:
        background_tasks.add_task(bulk_delete_blobs_from_storage, blob_names)

    await db.delete(collection)
    await db.commit()
    return {"message": "Successfully deleted the collection."}

from datetime import datetime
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

import services.collections as collections_service
from config import settings
from database import get_db
from dependencies.auth import get_current_user
from models import (
    Collection,
    Comment,
    Media,
    MediaType,
    Reaction,
    User,
    UserCollection,
)
from schemas import (
    CollectionCreate,
    CollectionMember,
    CollectionRetrieve,
    CollectionRetrieveDetailed,
    CollectionUpdate,
    MediaRetrieve,
    PaginatedResponse,
    UserRetrievePrivate,
    UserRetrievePublic,
)
from services.exceptions import (
    CollectionAccessDeniedError,
    CollectionMembershipChangedError,
    CollectionNotFoundError,
    InvalidCollectionCoverError,
    InvalidCollectionInvitationError,
)
from tasks.storage import bulk_delete_blobs_from_storage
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
        CollectionMember(
            id=membership.user.id,
            username=membership.user.username,
            created_at=membership.user.created_at,
            profile_image=membership.user.profile_image,
            user_role=membership.user_role,
        )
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
    new_collection = await collections_service.create_collection(
        db=db,
        data=create_collection,
        created_by_id=current_user.id,
    )
    return CollectionRetrieve.model_validate(new_collection)


@router.put("/{collection_id}")
async def update_collection(
    collection_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
    update_collection: Annotated[CollectionUpdate, Body()],
) -> CollectionRetrieve:
    try:
        collection = await collections_service.update_collection(
            db=db,
            collection_id=collection_id,
            current_user_id=current_user.id,
            data=update_collection,
        )
    except CollectionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except CollectionAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except InvalidCollectionCoverError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return CollectionRetrieve.model_validate(collection)


@router.post("/create-invitation/{collection_id}", status_code=status.HTTP_201_CREATED)
async def post_create_invitation(
    collection_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
) -> dict[str, str]:

    try:
        raw_token = await collections_service.create_invitation(
            collection_id=collection_id,
            db=db,
            current_user_id=current_user.id,
        )
    except CollectionAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    return {"invitation_token": raw_token}


@router.put("/accept-invitation/{token}", status_code=status.HTTP_200_OK)
async def accept_invitation(
    token: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
) -> dict[str, str]:

    try:
        await collections_service.accept_invitation(
            db=db,
            current_user_id=current_user.id,
            raw_token=token,
        )
    except InvalidCollectionInvitationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {"message": "Invitation accepted successfully."}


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

    try:
        # perform the leave collection logic and get the blob names to delete
        blob_names = await collections_service.leave_collection_and_list_blob_names(
            collection_id, db, current_user.id, keep_media=keep_media
        )
        # schedule the deletion of blobs from storage if there are any
        if blob_names:
            background_tasks.add_task(
                bulk_delete_blobs_from_storage,
                blob_names,
                bucket=settings.storage_bucket_collections,
            )
            background_tasks.add_task(
                bulk_delete_blobs_from_storage,
                blob_names,
                bucket=settings.storage_bucket_thumbnails,
            )
    except CollectionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except CollectionAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except CollectionMembershipChangedError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    return {"message": "Successfully left the collection."}


@router.delete("/delete-collection/{collection_id}", status_code=status.HTTP_200_OK)
async def delete_collection(
    collection_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    background_tasks: BackgroundTasks,
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
) -> dict[str, str]:
    try:
        blob_names = await collections_service.delete_collection_and_list_blob_names(
            collection_id, db, current_user.id
        )
        if blob_names:
            background_tasks.add_task(
                bulk_delete_blobs_from_storage,
                blob_names,
                bucket=settings.storage_bucket_collections,
            )
            background_tasks.add_task(
                bulk_delete_blobs_from_storage,
                blob_names,
                bucket=settings.storage_bucket_thumbnails,
            )
    except CollectionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except CollectionAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    return {"message": "Successfully deleted the collection."}

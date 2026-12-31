from typing import Annotated

from aiobotocore.client import AioBaseClient
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from pydantic import WithJsonSchema
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

import services.media as media_service
from config import settings
from database import get_db
from dependencies.auth import get_current_user
from models import (
    Comment,
    Media,
    Reaction,
    User,
    UserCollection,
)
from schemas import (
    CommentCreate,
    MediaBulkAction,
    MediaRetrieve,
    MediaRetrieveDetailed,
    ReactionCreate,
)
from services.access import require_collection_member
from services.exceptions import (
    CollectionAccessDeniedError,
    CommentAccessDeniedError,
    FileTooLargeError,
    MediaAccessDeniedError,
    ReactionAccessDeniedError,
    StorageLimitExceededError,
    StorageOperationError,
    UnsupportedMediaTypeError,
)
from storage import get_storage
from tasks.storage import (
    bulk_create_and_upload_thumbnails,
    bulk_delete_blobs_from_storage,
)

router = APIRouter(
    prefix="/media",
    tags=["media"],
)


async def get_stored_media(
    collection_id: int,
    filename: str,
    current_user_id: int,
    s3: AioBaseClient,
    db: AsyncSession,
    bucket: str,
) -> Response:

    await require_collection_member(db, collection_id, current_user_id)

    try:
        response = await s3.get_object(
            Bucket=bucket,
            Key=f"{collection_id}/{filename}",
        )
    except s3.exceptions.NoSuchKey as e:
        raise HTTPException(
            status_code=404,
            detail="Media not found",
        ) from e

    content = await response["Body"].read()
    content_type = response.get("ContentType", "application/octet-stream")
    if filename.lower().endswith(".pdf") and content_type == "application/octet-stream":
        content_type = "application/pdf"

    return Response(
        content=content,
        media_type=content_type,
    )


@router.get("/media-object/{collection_id:int}/{filename:str}")
async def get_media_object(
    collection_id: int,
    filename: str,
    current_user: Annotated[User, Depends(get_current_user)],
    s3: Annotated[AioBaseClient, Depends(get_storage)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:

    return await get_stored_media(
        collection_id=collection_id,
        filename=filename,
        current_user_id=current_user.id,
        s3=s3,
        db=db,
        bucket=settings.storage_bucket_collections,
    )


@router.post("/bulk-media-object")
async def get_bulk_media_object(
    data: MediaBulkAction,
    current_user: Annotated[User, Depends(get_current_user)],
    s3: Annotated[AioBaseClient, Depends(get_storage)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:

    archive = await media_service.bulk_prepare_download(
        db=db,
        s3=s3,
        media_ids=data.media_ids,
        current_user_id=current_user.id,
    )
    return Response(
        content=archive,
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="media-bulk.zip"',
        },
    )


@router.get("/media-thumbnail/{collection_id:int}/{filename:str}")
async def get_media_thumbnail(
    collection_id: int,
    filename: str,
    current_user: Annotated[User, Depends(get_current_user)],
    s3: Annotated[AioBaseClient, Depends(get_storage)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:

    return await get_stored_media(
        collection_id=collection_id,
        filename=filename,
        current_user_id=current_user.id,
        s3=s3,
        db=db,
        bucket=settings.storage_bucket_thumbnails,
    )


@router.get("/{media_id}")
async def get_media(
    media_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> MediaRetrieveDetailed:
    stmt = (
        select(Media)
        .execution_options(populate_existing=True)
        .options(
            selectinload(Media.uploaded_by),
            selectinload(Media.comments).selectinload(Comment.author),
            selectinload(Media.reactions).selectinload(Reaction.user),
        )
        .where(
            Media.id == media_id,
            Media.collection_id.in_(
                select(UserCollection.collection_id).where(
                    UserCollection.user_id == current_user.id
                )
            ),
        )
    )
    media = await db.scalar(stmt)
    if media is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Media not found or access denied.",
        )

    return MediaRetrieveDetailed.model_validate(media).model_copy(
        update={"popularity_score": len(media.comments) + len(media.reactions)}
    )


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_media(
    collection_id: int,
    files: Annotated[
        list[
            Annotated[
                UploadFile,
                WithJsonSchema(
                    {
                        "type": "string",
                        "format": "binary",
                    }
                ),
            ]
        ],
        File(description="Select one or more files"),
    ],
    s3: Annotated[AioBaseClient, Depends(get_storage)],
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    background_tasks: BackgroundTasks,
) -> list[MediaRetrieve]:

    try:
        media_items = await media_service.upload_media_items(
            collection_id=collection_id,
            files=files,
            db=db,
            s3=s3,
            current_user_id=current_user.id,
        )
    except CollectionAccessDeniedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (FileTooLargeError, StorageLimitExceededError) as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except UnsupportedMediaTypeError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    except StorageOperationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    background_tasks.add_task(
        bulk_create_and_upload_thumbnails,
        media_items=media_items,
    )

    media_objs = [media_item for media_item, _ in media_items]

    response = [MediaRetrieve.model_validate(media_obj) for media_obj in media_objs]

    return response


@router.delete("/bulk", status_code=status.HTTP_200_OK)
async def delete_media_bulk(
    data: MediaBulkAction,
    db: Annotated[AsyncSession, Depends(get_db)],
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[str, str]:

    blob_names = await media_service.bulk_delete_media_and_list_blobs(
        db=db,
        media_ids=data.media_ids,
        current_user_id=current_user.id,
    )

    all_media = len(set(data.media_ids))
    deleted_media = len(blob_names)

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
    return {
        "detail": f"Deleted {deleted_media} out of {all_media} media items.",
    }


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media(
    media_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    s3: Annotated[AioBaseClient, Depends(get_storage)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:

    try:
        await media_service.delete_media_item(
            db=db,
            s3=s3,
            media_id=media_id,
            current_user_id=current_user.id,
        )
    except MediaAccessDeniedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except StorageOperationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return


@router.post("/comment/{media_id}", status_code=status.HTTP_201_CREATED)
async def comment_media(
    media_id: int,
    comment_data: CommentCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    try:
        await media_service.comment_media(
            db=db,
            media_id=media_id,
            current_user_id=current_user.id,
            data=comment_data,
        )
    except MediaAccessDeniedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/comment/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_comment(
    comment_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    try:
        await media_service.delete_comment(
            db=db,
            comment_id=comment_id,
            current_user_id=current_user.id,
        )
    except CommentAccessDeniedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/react/{media_id}", status_code=status.HTTP_201_CREATED)
async def react_to_media(
    media_id: int,
    reaction_data: ReactionCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    try:
        await media_service.react_to_media(
            db=db,
            media_id=media_id,
            current_user_id=current_user.id,
            data=reaction_data,
        )
    except MediaAccessDeniedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/react/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_reaction_from_media(
    media_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    try:
        await media_service.remove_reaction(
            db=db,
            media_id=media_id,
            current_user_id=current_user.id,
        )
    except ReactionAccessDeniedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

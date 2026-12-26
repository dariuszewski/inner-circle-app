from fastapi import HTTPException, UploadFile, status
from fastapi.concurrency import asynccontextmanager

from config import settings
from models import Media
from storage import get_storage
from utils.logging_config import logger
from utils.media import make_thumbnail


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


async def bulk_create_and_upload_thumbnails(
    media_items: list[tuple[Media, UploadFile]],
) -> None:
    if not media_items:
        return

    for media, upload_file in media_items:
        try:
            thumbnail = await make_thumbnail(upload_file)
        except HTTPException as exc:
            if exc.status_code == status.HTTP_415_UNSUPPORTED_MEDIA_TYPE:
                continue
            raise

        thumbnail_key = f"{media.collection_id}/{media.file_path}"
        try:
            async with asynccontextmanager(get_storage)() as s3:
                result = await s3.put_object(
                    Bucket=settings.storage_bucket_thumbnails,
                    Key=thumbnail_key,
                    Body=await thumbnail.read(),
                    ContentType=thumbnail.content_type,
                )
                errors = result.get("Errors", [])
                if errors:
                    raise RuntimeError(f"Failed to upload storage objects: {errors}")
        except Exception:
            logger.exception(
                "Background blob upload failed for keys: %s",
                thumbnail_key,
            )
            raise

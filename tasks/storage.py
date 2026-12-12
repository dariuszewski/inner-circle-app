from fastapi import UploadFile
from fastapi.concurrency import asynccontextmanager

from config import settings
from models import Media, MediaType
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
        if media.media_type == MediaType.IMAGE:
            thumbnail = await make_thumbnail(upload_file)
            try:
                async with asynccontextmanager(get_storage)() as s3:
                    result = await s3.put_object(
                        Bucket=settings.storage_bucket_thumbnails,
                        Key=f"{media.collection_id}/{media.file_path}",
                        Body=await thumbnail.read(),
                    )
                    errors = result.get("Errors", [])
                    if errors:
                        raise RuntimeError(
                            f"Failed to upload storage objects: {errors}"
                        )
            except Exception:
                logger.exception(
                    "Background blob upload failed for keys: %s",
                    f"{media.collection_id}/{media.file_path}",
                )
                raise

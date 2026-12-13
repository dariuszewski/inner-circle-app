from io import BytesIO

from fastapi import HTTPException, UploadFile, status
from PIL import Image
from starlette.datastructures import Headers

from models import MediaType
from services.exceptions import UnsupportedMediaTypeError


async def get_upload_file_size(file: UploadFile) -> int:
    size = 0
    try:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
    finally:
        await file.seek(0)
    return size


async def get_media_type(raw_media_type: str | None) -> str:
    if raw_media_type is None:
        raise UnsupportedMediaTypeError(raw_media_type)

    if raw_media_type.startswith("image/"):
        return MediaType.IMAGE
    elif raw_media_type.startswith("video/"):
        return MediaType.VIDEO
    elif raw_media_type.startswith("application/pdf"):
        return MediaType.PDF
    else:
        raise UnsupportedMediaTypeError(raw_media_type)


async def make_thumbnail(file: UploadFile) -> UploadFile:
    media_type = await get_media_type(file.content_type)
    if media_type != MediaType.IMAGE:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)
    await file.seek(0)
    with Image.open(file.file) as source:
        image = source.convert("RGB")
        image.thumbnail((256, 256))

        buffer = BytesIO()
        image.save(
            buffer,
            format="WEBP",
            quality=75,
            method=6,
        )

    buffer.seek(0)

    await file.seek(0)
    return UploadFile(
        filename=file.filename,
        file=buffer,
        headers=Headers({"content-type": "image/webp"}),
    )

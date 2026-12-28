from contextlib import closing
from io import BytesIO
from pathlib import Path
from threading import Lock

import av
import pypdfium2 as pdfium  # type: ignore[import-untyped]
from fastapi import HTTPException, UploadFile, status
from PIL import Image
from starlette.concurrency import run_in_threadpool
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
    if media_type == MediaType.IMAGE:
        return await make_image_thumbnail(file)
    elif media_type == MediaType.PDF:
        return await make_pdf_thumbnail(file)
    elif media_type == MediaType.VIDEO:
        return await make_video_thumbnail(file)
    raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)


async def make_image_thumbnail(file: UploadFile) -> UploadFile:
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


pdfium_lock = Lock()


def orient_video_thumbnail(image: Image.Image, rotation: float) -> Image.Image:
    if not rotation:
        return image
    return image.rotate(rotation, expand=True)


async def make_pdf_thumbnail(file: UploadFile) -> UploadFile:
    media_type = await get_media_type(file.content_type)

    if media_type != MediaType.PDF:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)

    def generate() -> BytesIO:
        buffer = BytesIO()

        with pdfium_lock, pdfium.PdfDocument(file.file) as pdf:
            if len(pdf) == 0:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="PDF contains no pages",
                )

            with closing(pdf[0]) as page:
                width, height = page.get_size()
                scale = min(400 / width, 600 / height)

                with (
                    closing(page.render(scale=scale)) as bitmap,
                    bitmap.to_pil() as image,
                ):
                    image.save(buffer, format="WEBP", quality=85)

        buffer.seek(0)
        return buffer

    await file.seek(0)

    try:
        buffer = await run_in_threadpool(generate)
    except pdfium.PdfiumError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unable to render PDF",
        ) from exc
    finally:
        await file.seek(0)

    return UploadFile(
        file=buffer,
        filename=f"{Path(file.filename or 'document').stem}.webp",
        size=buffer.getbuffer().nbytes,
        headers=Headers({"content-type": "image/webp"}),
    )


async def make_video_thumbnail(file: UploadFile) -> UploadFile:
    media_type = await get_media_type(file.content_type)

    if media_type != MediaType.VIDEO:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE)

    await file.seek(0)
    with av.open(file.file, mode="r") as container:
        frame = next(container.decode(video=0), None)
        if frame is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Unable to extract video frame",
            )

        image = orient_video_thumbnail(frame.to_image(), frame.rotation)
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
        filename=f"{Path(file.filename or 'video').stem}.webp",
        file=buffer,
        size=buffer.getbuffer().nbytes,
        headers=Headers({"content-type": "image/webp"}),
    )

import io

import pytest
from fastapi import UploadFile

from models import MediaType
from services.exceptions import UnsupportedMediaTypeError
from utils.media import get_media_type


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("raw_media_type", "expected"),
    [
        ("image/png", MediaType.IMAGE),
        ("video/mp4", MediaType.VIDEO),
        ("application/pdf", MediaType.PDF),
    ],
)
async def test_get_media_type_accepts_supported_types(
    raw_media_type: str,
    expected: str,
) -> None:
    assert await get_media_type(raw_media_type) == expected


@pytest.mark.anyio
@pytest.mark.parametrize("raw_media_type", [None, "text/plain"])
async def test_get_media_type_rejects_unsupported_types(
    raw_media_type: str | None,
) -> None:
    with pytest.raises(UnsupportedMediaTypeError):
        await get_media_type(raw_media_type)


class FakeUploadFile(UploadFile):
    def __init__(self, chunks: list[bytes]) -> None:
        super().__init__(
            file=io.BytesIO(b"".join(chunks)),
            filename="fake.bin",
            headers=None,
        )

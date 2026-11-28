from collections.abc import AsyncGenerator

import aioboto3
from aiobotocore.client import AioBaseClient

from config import settings


def build_session() -> aioboto3.Session:
    return aioboto3.Session()


session = build_session()


async def get_storage() -> AsyncGenerator[AioBaseClient, None]:
    async with session.client(
        "s3",
        endpoint_url=settings.storage_url,
        aws_access_key_id=settings.storage_access_key,
        aws_secret_access_key=settings.storage_secret_key,
        region_name="us-east-1",
    ) as client:
        yield client


async def ensure_bucket(bucket_name: str) -> None:
    async for client in get_storage():
        response = await client.list_buckets()
        existing_buckets = {bucket["Name"] for bucket in response.get("Buckets", [])}
        if bucket_name not in existing_buckets:
            await client.create_bucket(Bucket=bucket_name)


__all__ = [
    "build_session",
    "ensure_bucket",
    "get_storage",
    "session",
]

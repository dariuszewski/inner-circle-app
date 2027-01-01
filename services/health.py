import asyncio
import smtplib
from smtplib import SMTP, SMTP_SSL
from typing import Literal

from aiobotocore.client import AioBaseClient
from botocore.exceptions import BotoCoreError, ClientError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from utils.logging_config import logger

HealthStatus = Literal["ok", "unavailable"]
HEALTH_CHECK_TIMEOUT_SECONDS = 30


def check_email_health() -> None:
    if settings.smtp_secure:
        if settings.smtp_username is None or settings.smtp_password is None:
            raise RuntimeError("SMTP credentials are required for secure SMTP.")

        with SMTP_SSL(
            settings.smtp_host,
            settings.smtp_port,
            timeout=HEALTH_CHECK_TIMEOUT_SECONDS,
        ) as smtp:
            smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.noop()
    else:
        with SMTP(
            settings.smtp_host,
            settings.smtp_port,
            timeout=HEALTH_CHECK_TIMEOUT_SECONDS,
        ) as smtp:
            smtp.noop()


async def check_email_health_async() -> bool:
    try:
        await asyncio.wait_for(
            asyncio.to_thread(check_email_health),
            timeout=HEALTH_CHECK_TIMEOUT_SECONDS,
        )
    except (OSError, RuntimeError, smtplib.SMTPException, TimeoutError):
        logger.exception("Email health check failed")
        return False
    return True


async def check_storage_health(s3: AioBaseClient) -> bool:
    try:
        await asyncio.wait_for(
            s3.list_buckets(),
            timeout=HEALTH_CHECK_TIMEOUT_SECONDS,
        )
    except (BotoCoreError, ClientError, OSError, TimeoutError):
        logger.exception("Storage health check failed")
        return False
    return True


async def check_database_health(db: AsyncSession) -> bool:
    try:
        await asyncio.wait_for(
            db.execute(text("SELECT 1")),
            timeout=HEALTH_CHECK_TIMEOUT_SECONDS,
        )
    except (SQLAlchemyError, OSError, TimeoutError):
        logger.exception("Database health check failed")
        return False
    return True


async def check_all_health(
    s3: AioBaseClient,
    db: AsyncSession,
) -> dict[str, HealthStatus]:
    email_healthy, storage_healthy, database_healthy = await asyncio.gather(
        check_email_health_async(),
        check_storage_health(s3),
        check_database_health(db),
    )
    return {
        "database": "ok" if database_healthy else "unavailable",
        "email": "ok" if email_healthy else "unavailable",
        "storage": "ok" if storage_healthy else "unavailable",
    }

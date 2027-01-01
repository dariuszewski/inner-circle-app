from typing import Annotated

from aiobotocore.client import AioBaseClient
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

import services.health as health_service
from database import get_db
from storage import get_storage

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/ready")
async def health_ready(
    s3: Annotated[AioBaseClient, Depends(get_storage)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> JSONResponse:
    checks = await health_service.check_all_health(s3, db)
    healthy = all(value == "ok" for value in checks.values())
    unavailable = [name for name, value in checks.items() if value != "ok"]

    if healthy:
        detail = "All services are up and running"
        status_code = status.HTTP_200_OK
    else:
        detail = f"Services unavailable: {', '.join(unavailable)}"
        status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return JSONResponse(
        status_code=status_code,
        content={
            "detail": detail,
            "checks": checks,
        },
    )


@router.get("/backend")
async def health_backend() -> Response:
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/email")
async def health_email() -> Response:
    healthy = await health_service.check_email_health_async()
    return Response(
        status_code=status.HTTP_204_NO_CONTENT
        if healthy
        else status.HTTP_503_SERVICE_UNAVAILABLE,
    )


@router.get("/storage")
async def health_storage(
    s3: Annotated[AioBaseClient, Depends(get_storage)],
) -> Response:
    healthy = await health_service.check_storage_health(s3)
    return Response(
        status_code=status.HTTP_204_NO_CONTENT
        if healthy
        else status.HTTP_503_SERVICE_UNAVAILABLE,
    )


@router.get("/database")
async def health_database(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    healthy = await health_service.check_database_health(db)
    return Response(
        status_code=status.HTTP_204_NO_CONTENT
        if healthy
        else status.HTTP_503_SERVICE_UNAVAILABLE,
    )

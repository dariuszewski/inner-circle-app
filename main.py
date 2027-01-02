import asyncio
import pathlib
import smtplib
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import (
    Body,
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Request,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import EmailStr
from slowapi.errors import RateLimitExceeded

from config import settings
from database import AsyncSessionLocal, engine
from dependencies.auth import get_current_user
from models import Base, UserRole
from rate_limiting import limiter, rate_limit_exceeded_handler
from routes.chat import router as chat_router
from routes.collections import router as collection_router
from routes.health import router as health_router
from routes.media import router as media_router
from routes.users import router as user_router
from schemas import UserRetrievePrivate
from tasks.email import send_test_email
from utils.bootstrap import ensure_superuser
from utils.logging_config import logger, request_id_context


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:

    # local helper
    # for bucket_name in (
    #     settings.storage_bucket_profile_pictures,
    #     settings.storage_bucket_collections,
    #     settings.storage_bucket_thumbnails,
    # ):
    #     await ensure_bucket(bucket_name)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal.begin() as db:
        await ensure_superuser(db)

    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(
    lifespan=lifespan,
    title=settings.app_title,
    version=settings.app_version,
    description=settings.app_description,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
app.include_router(user_router, prefix="/api")
app.include_router(collection_router, prefix="/api")
app.include_router(media_router, prefix="/api")
app.include_router(health_router, prefix="/api")
app.include_router(chat_router, prefix="/api")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allow_origins,
    allow_credentials=True,
    allow_methods=settings.cors_allow_methods,
    allow_headers=settings.cors_allow_headers,
)


@app.middleware("http")
async def add_request_id(request: Request, call_next: Any) -> Any:
    request_id = str(uuid.uuid4())
    token = request_id_context.set(request_id)

    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "%s %s status=%s",
            request.method,
            request.url.path,
            response.status_code,
        )
        return response
    finally:
        request_id_context.reset(token)


@app.get("/api/")
async def read_root(
    accept_language: Annotated[str | None, Header()] = None,
) -> dict:
    if accept_language and accept_language.startswith("pl"):
        return {"message": "Witaj, Świecie!"}

    return {"message": "Hello, World!"}


@app.get("/api/upload-limit")
async def get_upload_limit() -> dict[str, int]:
    return {"max_upload_size_bytes": settings.max_upload_size_bytes}


@app.post("/api/email_test")
@limiter.limit("5/hour")
async def email_test(
    request: Request,
    email: Annotated[EmailStr, Body()],
    username: Annotated[str, Body(min_length=1, max_length=80)],
    note: Annotated[str, Body(min_length=1, max_length=500)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
) -> dict[str, str]:
    if current_user.user_role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required.",
        )

    recipient = str(email)
    try:
        await asyncio.to_thread(
            send_test_email,
            recipient,
            username,
            note,
        )
    except (OSError, smtplib.SMTPException) as error:
        logger.exception("Failed to send test email")
        print(error)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not deliver test email to the configured SMTP server.",
        ) from error

    return {"message": "Test email sent.", "recipient": recipient}


frontend_dist = pathlib.Path(__file__).parent / "frontend" / "dist"
logger.info("frontend_dist=%s exists=%s", frontend_dist, frontend_dist.exists())
if frontend_dist.exists():

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        if (
            full_path.startswith("api")
            or full_path.startswith("docs")
            or full_path.startswith("redoc")
            or full_path.startswith("openapi.json")
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Not Found"
            )

        file_path = frontend_dist / full_path
        if full_path and file_path.is_file():
            return FileResponse(file_path)

        return FileResponse(frontend_dist / "index.html")
else:

    @app.get("/")
    async def read_root_fallback() -> dict:
        return {"message": "Hello, World!"}

from math import ceil
from typing import Annotated
from urllib.parse import quote

from aiobotocore.client import AioBaseClient
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Depends,
    File,
    Form,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

import services.authentication as authentication_service
import services.token_verification as token_verification_service
import services.users as user_service
from config import settings
from database import get_db
from dependencies.auth import get_current_active_user, get_current_user
from models import (
    User,
    UserCollection,
    UserRole,
    VerificationTokenPurpose,
)
from rate_limiting import limiter
from schemas import (
    LogoutRequest,
    PaginatedResponse,
    PasswordResetConfirm,
    RefreshTokenRequest,
    Token,
    UserCreate,
    UserRetrievePrivate,
    UserRetrievePublic,
    UserUpdateEmail,
    VerificationRequestResponse,
    VerificationTokenRequest,
)
from services.exceptions import (
    DemoAccountRequiredError,
    EmailAlreadyInUseError,
    EmailUnchangedError,
    ExpiredOrInvalidTokenError,
    FileTooLargeError,
    InvalidPasswordResetTokenError,
    InvalidProfileImageTypeError,
    InvalidRefreshTokenError,
    LoginFailedError,
    RefreshTokenExpiredError,
    RefreshTokenReuseDetectedError,
    RefreshTokenRevokedError,
    StorageOperationError,
    UserAlreadyExistsError,
    UsernameAlreadyInUseError,
    UserNoLongerExistsError,
)
from storage import get_storage
from tasks.email import (
    send_account_deletion_email,
    send_demo_elevation_email,
    send_email_change_notice,
    send_email_change_verification_email,
    send_password_changed_email,
    send_password_reset_email,
    send_registration_verification_email,
    send_welcome_email,
)
from tasks.storage import bulk_delete_blobs_from_storage

router = APIRouter(prefix="/users", tags=["users"])

RESET_REQUEST_DETAIL = (
    "If an account exists for this email, a reset link has been sent."
)


def frontend_token_link(path: str, token: str) -> str:
    base_url = settings.base_url.rstrip("/")
    return f"{base_url}/{path}#token={quote(token, safe='')}"


def _schedule_account_deletion(
    background_tasks: BackgroundTasks,
    collection_blob_names: list[str],
    profile_image: str | None,
) -> None:
    if collection_blob_names:
        background_tasks.add_task(
            bulk_delete_blobs_from_storage,
            collection_blob_names,
        )
        background_tasks.add_task(
            bulk_delete_blobs_from_storage,
            collection_blob_names,
            bucket=settings.storage_bucket_thumbnails,
        )
    if profile_image:
        background_tasks.add_task(
            bulk_delete_blobs_from_storage,
            [profile_image],
            bucket=settings.storage_bucket_profile_pictures,
        )


@router.get("")
async def get_users(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_active_user)],
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    per_page: Annotated[int, Query(ge=1, le=50, description="Items per page")] = 10,
    username: Annotated[str | None, Query(description="Filter by username")] = None,
) -> PaginatedResponse[UserRetrievePublic]:
    if current_user.user_role == UserRole.ADMIN:
        users_query = select(User)
    else:
        users_query = (
            select(User)
            .join(UserCollection, UserCollection.user_id == User.id)
            .where(
                UserCollection.collection_id.in_(
                    select(UserCollection.collection_id).where(
                        UserCollection.user_id == current_user.id
                    )
                )
            )
            .where(User.id != current_user.id)
            .distinct()
        )

    if username:
        users_query = users_query.where(User.username.ilike(f"%{username}%"))

    total_items = (
        await db.scalar(select(func.count()).select_from(users_query.subquery())) or 0
    )

    query = await db.execute(users_query.offset((page - 1) * per_page).limit(per_page))
    users = query.scalars().all()

    return PaginatedResponse[UserRetrievePublic](
        total_items=total_items,
        page=page,
        per_page=per_page,
        total_pages=ceil(total_items / per_page) if total_items else 0,
        items=[UserRetrievePublic.model_validate(user) for user in users],
    )


@router.get("/{user_id:int}")
async def get_user(
    user_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_active_user)],
) -> UserRetrievePublic | None:
    if current_user.user_role != UserRole.ADMIN and current_user.id != user_id:
        shares_collection = await db.scalar(
            select(
                exists(
                    select(UserCollection.collection_id)
                    .where(UserCollection.user_id == user_id)
                    .where(
                        UserCollection.collection_id.in_(
                            select(UserCollection.collection_id).where(
                                UserCollection.user_id == current_user.id
                            )
                        )
                    )
                )
            )
        )
        if not shares_collection:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
    query = await db.execute(select(User).where(User.id == user_id))
    user = query.scalar_one_or_none()
    return UserRetrievePublic.model_validate(user)


@router.get(
    "/profile-image/{profile_image:str}",
    response_model=None,
)
async def get_profile_image(
    s3: Annotated[AioBaseClient, Depends(get_storage)],
    profile_image: Annotated[str, Path()],
) -> Response:
    try:
        response = await s3.get_object(
            Bucket=settings.storage_bucket_profile_pictures,
            Key=profile_image,
        )
    except s3.exceptions.NoSuchKey as e:
        raise HTTPException(
            status_code=404,
            detail="Profile image not found",
        ) from e

    content = await response["Body"].read()

    return Response(
        content=content,
        media_type=response.get(
            "ContentType",
            "application/octet-stream",
        ),
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
@limiter.limit("5/hour")
async def create_user(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
    user_create: Annotated[UserCreate, Body()],
) -> VerificationRequestResponse:
    try:
        registration_result = await user_service.register_user(db, user_create)
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    if registration_result.user.user_role != UserRole.DEMO:
        new_user = registration_result.user
        raw_token = registration_result.verification_token
        assert raw_token is not None

        verification_link = frontend_token_link("verify", raw_token)
        background_tasks.add_task(
            send_registration_verification_email,
            new_user.email,
            new_user.username,
            verification_link,
        )
        detail = "Registration successful. Please verify your account."
    else:
        detail = "Successfully registered as a demo user."

    return VerificationRequestResponse(detail=detail)


@router.patch("/elevate-demo")
@limiter.limit("5/hour")
async def register_demo_user_as_regular(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
    email_registration: Annotated[UserUpdateEmail, Body()],
) -> VerificationRequestResponse:
    try:
        result = await user_service.request_demo_elevation(
            db=db,
            current_user_id=current_user.id,
            email=str(email_registration.email),
        )
    except DemoAccountRequiredError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EmailAlreadyInUseError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except UserNoLongerExistsError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    verification_link = frontend_token_link("verify", result.verification_token)

    background_tasks.add_task(
        send_demo_elevation_email,
        result.email,
        result.user.username,
        verification_link,
    )

    return VerificationRequestResponse(
        detail="A verification email was sent to your new email address.",
    )


@router.patch("/update")
@limiter.limit("30/hour")
async def update_user(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    s3: Annotated[AioBaseClient, Depends(get_storage)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_active_user)],
    username: Annotated[
        str | None, Form(min_length=3, max_length=30, strip_whitespace=True)
    ] = None,
    profile_image: Annotated[UploadFile | None, File()] = None,
) -> UserRetrievePrivate:
    try:
        return await user_service.update_user(
            db=db,
            s3=s3,
            current_user_id=current_user.id,
            username=username,
            profile_image=profile_image,
        )
    except UsernameAlreadyInUseError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except InvalidProfileImageTypeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileTooLargeError as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except StorageOperationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except UserNoLongerExistsError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@router.post("/change-email")
@limiter.limit("5/hour")
async def change_user_email(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_active_user)],
    email_change: Annotated[UserUpdateEmail, Body()],
) -> VerificationRequestResponse:
    try:
        result = await user_service.request_email_change(
            db=db,
            current_user_id=current_user.id,
            email=str(email_change.email),
        )
    except EmailUnchangedError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except EmailAlreadyInUseError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except UserNoLongerExistsError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    verification_link = frontend_token_link("verify", result.verification_token)

    background_tasks.add_task(
        send_email_change_verification_email,
        result.future_email,
        result.user.username,
        verification_link,
        settings.verification_token_expire_hours,
    )
    background_tasks.add_task(
        send_email_change_notice,
        result.current_email,
        result.user.username,
        result.future_email,
    )

    return VerificationRequestResponse(
        detail="A verification email was sent to your new email address.",
    )


@router.post("/reset-password")
@limiter.limit("3/hour")
async def request_password_reset(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
    email: Annotated[UserUpdateEmail, Body()],
) -> VerificationRequestResponse:
    result = await user_service.request_password_reset(
        db=db,
        email=str(email.email),
    )

    if result is not None:
        verification_link = frontend_token_link(
            "reset-password", result.verification_token
        )

        background_tasks.add_task(
            send_password_reset_email,
            result.user.email,
            result.user.username,
            verification_link,
            settings.verification_token_expire_hours,
        )

    return VerificationRequestResponse(detail=RESET_REQUEST_DETAIL)


@router.post("/reset-password/confirm")
@limiter.limit("5/hour")
async def confirm_password_reset(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
    confirm: Annotated[PasswordResetConfirm, Body()],
) -> dict[str, str]:
    try:
        result = await user_service.confirm_password_reset(db, confirm)
    except InvalidPasswordResetTokenError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    background_tasks.add_task(
        send_password_changed_email,
        result.user.email,
        result.user.username,
    )
    return {"detail": "Password reset successfully."}


@router.post("/account-deletion")
@limiter.limit("5/hour")
async def request_account_deletion(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
) -> VerificationRequestResponse:
    try:
        result = await user_service.request_account_deletion(
            db=db,
            current_user_id=current_user.id,
        )
    except UserNoLongerExistsError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if result.deleted:
        _schedule_account_deletion(
            background_tasks,
            result.collection_blob_names or [],
            result.profile_image,
        )
        return VerificationRequestResponse(detail="Account deleted successfully.")

    assert result.verification_token is not None
    verification_link = frontend_token_link("verify", result.verification_token)
    background_tasks.add_task(
        send_account_deletion_email,
        result.user.email,
        result.user.username,
        verification_link,
        settings.verification_token_expire_hours,
    )

    return VerificationRequestResponse(
        detail="A confirmation email was sent to your account email address.",
    )


@router.post("/verify")
@limiter.limit("10/hour")
async def verify_verification_token(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
    verification_request: Annotated[VerificationTokenRequest, Body()],
) -> dict[str, str]:
    try:
        verification = await token_verification_service.verify_token(
            db,
            verification_request.token,
        )
    except ExpiredOrInvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    if verification.purpose == VerificationTokenPurpose.USER_REGISTRATION:
        result = await token_verification_service.verify_user_registration_token(
            db, verification
        )
        background_tasks.add_task(send_welcome_email, result.email, result.username)
        return {"detail": "Account verified successfully."}

    elif verification.purpose == VerificationTokenPurpose.DEMO_USER_ELEVATION:
        result = await token_verification_service.verify_demo_user_elevation_token(
            db, verification
        )
        background_tasks.add_task(send_welcome_email, result.email, result.username)
        return {"detail": "Account elevated successfully."}

    elif verification.purpose == VerificationTokenPurpose.EMAIL_CHANGE:
        await token_verification_service.verify_email_change_token(db, verification)
        return {"detail": "Email changed successfully."}

    elif verification.purpose == VerificationTokenPurpose.ACCOUNT_DELETION:
        (
            collection_blob_names,
            profile_image,
        ) = await token_verification_service.verify_account_deletion_token(
            db, verification
        )
        _schedule_account_deletion(
            background_tasks, collection_blob_names, profile_image
        )
        return {"detail": "Account deleted successfully."}
    else:
        # this code is unreachable in a normal app flow
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification purpose.",
        )


@router.post("/token")
@limiter.limit("5/minute")
async def login_for_access_token(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> Token:
    try:
        tokens = await authentication_service.login_for_access_token(db, form_data)
        access_token = tokens["access_token"]
        refresh_token_raw = tokens["refresh_token"]
    except LoginFailedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    return Token(
        access_token=access_token,
        refresh_token=refresh_token_raw,
        token_type="bearer",
    )


@router.post("/refresh")
@limiter.limit("10/minute")
async def refresh_access_token(
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    refresh_request: Annotated[RefreshTokenRequest, Body()],
) -> Token:

    try:
        tokens = await authentication_service.refresh_access_token(db, refresh_request)
        new_access_token = tokens["access_token"]
        new_refresh_token_raw = tokens["refresh_token"]
    except InvalidRefreshTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except RefreshTokenReuseDetectedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except RefreshTokenExpiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except RefreshTokenRevokedError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except UserNoLongerExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    return Token(
        access_token=new_access_token,
        refresh_token=new_refresh_token_raw,
        token_type="bearer",
    )


@router.post("/logout")
async def logout_user(
    db: Annotated[AsyncSession, Depends(get_db)],
    logout_request: Annotated[LogoutRequest, Body()],
) -> dict[str, str]:
    revoked = await authentication_service.revoke_refresh_token(db, logout_request)
    if not revoked:
        return {"detail": "Refresh token already invalid or not found."}
    return {"detail": "Refresh token revoked."}


@router.get("/me")
async def get_users_me(
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_user)],
) -> UserRetrievePrivate:
    return UserRetrievePrivate.model_validate(current_user)

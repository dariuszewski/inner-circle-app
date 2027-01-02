import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from aiobotocore.client import AioBaseClient
from fastapi import UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models import (
    MediaType,
    RefreshToken,
    User,
    UserCollection,
    UserRole,
    VerificationToken,
    VerificationTokenPurpose,
)
from schemas import (
    PasswordResetConfirm,
    RegistrationResult,
    UserCreate,
    UserRetrievePrivate,
)
from services.chat import delete_user_chat_data
from services.collections import leave_collection_and_list_blob_names
from services.exceptions import (
    DemoAccountRequiredError,
    EmailAlreadyInUseError,
    EmailUnchangedError,
    FileTooLargeError,
    InvalidPasswordResetTokenError,
    InvalidProfileImageTypeError,
    StorageOperationError,
    UserAlreadyExistsError,
    UsernameAlreadyInUseError,
    UserNoLongerExistsError,
)
from utils.auth import (
    create_verification_token,
    get_password_hash,
    hash_token,
    invalidate_refresh_token_family,
)
from utils.logging_config import logger
from utils.media import get_media_type, get_upload_file_size


@dataclass
class AccountDeletionRequestResult:
    user: UserRetrievePrivate
    deleted: bool
    verification_token: str | None = None
    collection_blob_names: list[str] | None = None
    profile_image: str | None = None


@dataclass
class DemoElevationResult:
    user: UserRetrievePrivate
    email: str
    verification_token: str


@dataclass
class EmailChangeResult:
    user: UserRetrievePrivate
    current_email: str
    future_email: str
    verification_token: str


@dataclass
class PasswordResetRequestResult:
    user: UserRetrievePrivate
    verification_token: str


@dataclass
class PasswordResetResult:
    user: UserRetrievePrivate


async def register_user(
    db: AsyncSession, user_create: UserCreate
) -> RegistrationResult:
    user_role = UserRole.REGULAR
    if user_create.email is None:
        user_create.email = f"demo_{uuid.uuid4().hex[:8]}@icapp.com"
        user_role = UserRole.DEMO

    existing_user = await db.scalar(
        select(User).where(
            or_(
                func.lower(User.username) == user_create.username.strip(),
                func.lower(User.email) == user_create.email.lower(),
            )
        )
    )

    if existing_user is not None:
        raise UserAlreadyExistsError()

    new_user = User(
        username=user_create.username,
        email=user_create.email.lower(),
        hashed_password=get_password_hash(user_create.password),
        user_role=user_role,
    )
    db.add(new_user)
    await db.flush()

    # demo accounts are exempt from verification, so no token/link is needed
    if user_role == UserRole.DEMO:
        await db.commit()
        await db.refresh(new_user)
        return RegistrationResult(
            user=UserRetrievePrivate.model_validate(new_user), verification_token=None
        )

    raw_token, token_hash, expires_at = create_verification_token()
    db.add(
        VerificationToken(
            user_id=new_user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            current_email=new_user.email,
            purpose=VerificationTokenPurpose.USER_REGISTRATION,
        )
    )
    await db.commit()

    return RegistrationResult(
        user=UserRetrievePrivate.model_validate(new_user), verification_token=raw_token
    )


async def request_demo_elevation(
    db: AsyncSession,
    current_user_id: int,
    email: str,
) -> DemoElevationResult:
    user = await db.get(User, current_user_id)
    if user is None:
        raise UserNoLongerExistsError()
    if user.user_role != UserRole.DEMO:
        raise DemoAccountRequiredError()

    future_email = email.lower()
    existing_user = await db.scalar(
        select(User).where(func.lower(User.email) == future_email)
    )
    if existing_user is not None and existing_user.id != user.id:
        raise EmailAlreadyInUseError()

    raw_token, token_hash, expires_at = create_verification_token()
    db.add(
        VerificationToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            future_email=future_email,
            purpose=VerificationTokenPurpose.DEMO_USER_ELEVATION,
        )
    )
    await db.commit()
    return DemoElevationResult(
        user=UserRetrievePrivate.model_validate(user),
        email=future_email,
        verification_token=raw_token,
    )


async def request_email_change(
    db: AsyncSession,
    current_user_id: int,
    email: str,
) -> EmailChangeResult:
    user = await db.get(User, current_user_id)
    if user is None:
        raise UserNoLongerExistsError()

    current_email = user.email.lower()
    future_email = email.lower()
    if future_email == current_email:
        raise EmailUnchangedError()

    existing_user = await db.scalar(
        select(User).where(func.lower(User.email) == future_email)
    )
    if existing_user is not None and existing_user.id != user.id:
        raise EmailAlreadyInUseError()

    raw_token, token_hash, expires_at = create_verification_token()
    db.add(
        VerificationToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            current_email=current_email,
            future_email=future_email,
            purpose=VerificationTokenPurpose.EMAIL_CHANGE,
        )
    )
    await db.commit()
    return EmailChangeResult(
        user=UserRetrievePrivate.model_validate(user),
        current_email=current_email,
        future_email=future_email,
        verification_token=raw_token,
    )


async def request_password_reset(
    db: AsyncSession,
    email: str,
) -> PasswordResetRequestResult | None:
    user = await db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if user is None:
        return None

    raw_token, token_hash, expires_at = create_verification_token()
    db.add(
        VerificationToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            current_email=user.email,
            purpose=VerificationTokenPurpose.PASSWORD_RESET,
        )
    )
    await db.commit()
    return PasswordResetRequestResult(
        user=UserRetrievePrivate.model_validate(user),
        verification_token=raw_token,
    )


async def confirm_password_reset(
    db: AsyncSession,
    confirm: PasswordResetConfirm,
) -> PasswordResetResult:
    verification = await db.scalar(
        select(VerificationToken).where(
            VerificationToken.token_hash == hash_token(confirm.token),
            VerificationToken.purpose == VerificationTokenPurpose.PASSWORD_RESET,
            VerificationToken.expires_at > datetime.now(UTC),
            ~VerificationToken.is_used,
        )
    )
    user = await db.get(User, verification.user_id) if verification else None
    if verification is None or user is None:
        raise InvalidPasswordResetTokenError()

    user.hashed_password = get_password_hash(confirm.password)
    verification.is_used = True
    active_tokens = await db.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
        )
    )
    invalidate_refresh_token_family(active_tokens)
    await db.commit()
    return PasswordResetResult(user=UserRetrievePrivate.model_validate(user))


async def update_user(
    db: AsyncSession,
    s3: AioBaseClient,
    current_user_id: int,
    username: str | None = None,
    profile_image: UploadFile | None = None,
) -> UserRetrievePrivate:
    user = await db.get(User, current_user_id)
    if user is None:
        raise UserNoLongerExistsError()

    if username is not None:
        existing_user = await db.scalar(
            select(User).where(func.lower(User.username) == username.strip().lower())
        )
        if existing_user is not None and existing_user.id != user.id:
            raise UsernameAlreadyInUseError()
        user.username = username.strip()

    if profile_image is not None:
        filetype = await get_media_type(profile_image.content_type)
        if filetype != MediaType.IMAGE:
            raise InvalidProfileImageTypeError()

        file_size = await get_upload_file_size(profile_image)
        if file_size > settings.max_upload_size_bytes:
            raise FileTooLargeError(file_size, settings.max_upload_size_bytes)

        profile_image_name = f"{uuid.uuid4()}.jpg"
        try:
            await s3.put_object(
                Bucket=settings.storage_bucket_profile_pictures,
                Key=profile_image_name,
                Body=await profile_image.read(),
            )
        except Exception as exc:
            raise StorageOperationError(
                f"Failed to upload profile image: {exc}"
            ) from exc

        current_profile_image = user.profile_image
        user.profile_image = profile_image_name
        if current_profile_image:
            try:
                await s3.delete_object(
                    Bucket=settings.storage_bucket_profile_pictures,
                    Key=current_profile_image,
                )
            except Exception:
                logger.exception(
                    "Failed to delete old profile image: %s",
                    current_profile_image,
                )

    await db.commit()
    await db.refresh(user)
    return UserRetrievePrivate.model_validate(user)


async def delete_user_account(
    user: User,
    db: AsyncSession,
) -> tuple[list[str], str | None]:
    # Must run before leaving collections, which would detach the sender.
    await delete_user_chat_data(db, user.id)
    collection_ids = list(
        (
            await db.scalars(
                select(UserCollection.collection_id).where(
                    UserCollection.user_id == user.id
                )
            )
        ).all()
    )
    blob_names: list[str] = []
    for collection_id in collection_ids:
        blob_names.extend(
            await leave_collection_and_list_blob_names(
                collection_id,
                db=db,
                current_user_id=user.id,
                keep_media=False,
                commit=False,
            )
        )

    profile_image = user.profile_image
    await db.delete(user)
    return blob_names, profile_image


async def request_account_deletion(
    db: AsyncSession,
    current_user_id: int,
) -> AccountDeletionRequestResult:
    user = await db.get(User, current_user_id)
    if user is None:
        raise UserNoLongerExistsError()

    user_result = UserRetrievePrivate.model_validate(user)
    if user.user_role == UserRole.DEMO:
        collection_blob_names, profile_image = await delete_user_account(user, db)
        await db.commit()
        return AccountDeletionRequestResult(
            user=user_result,
            deleted=True,
            collection_blob_names=collection_blob_names,
            profile_image=profile_image,
        )

    raw_token, token_hash, expires_at = create_verification_token()
    db.add(
        VerificationToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            current_email=user.email,
            purpose=VerificationTokenPurpose.ACCOUNT_DELETION,
        )
    )
    await db.commit()
    return AccountDeletionRequestResult(
        user=user_result,
        deleted=False,
        verification_token=raw_token,
    )

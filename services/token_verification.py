from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import User, UserRole, VerificationToken, VerificationTokenPurpose
from schemas import UserRetrievePrivate
from services.exceptions import (
    ExpiredOrInvalidTokenError,
    InvalidVerificationPurposeError,
    UserNoLongerExistsError,
)
from services.users import delete_user_account
from utils.auth import hash_token


async def verify_token(db: AsyncSession, token: str) -> VerificationToken:
    token_hash = hash_token(token)

    result = await db.execute(
        select(VerificationToken).where(
            VerificationToken.token_hash == token_hash,
            VerificationToken.expires_at > datetime.now(UTC),
            ~VerificationToken.is_used,
        )
    )
    verification = result.scalar_one_or_none()

    if verification is None:
        raise ExpiredOrInvalidTokenError()

    return verification


async def verify_user_registration_token(
    db: AsyncSession, verification: VerificationToken
) -> UserRetrievePrivate:
    if verification.purpose != VerificationTokenPurpose.USER_REGISTRATION:
        raise InvalidVerificationPurposeError(
            incoming_purpose=verification.purpose,
            expected_purpose=VerificationTokenPurpose.USER_REGISTRATION,
        )
    user = await db.get(User, verification.user_id)
    if not user:
        raise UserNoLongerExistsError()
    user.is_verified = True
    verification.is_used = True
    await db.commit()
    return UserRetrievePrivate.model_validate(user)


async def verify_demo_user_elevation_token(
    db: AsyncSession, verification: VerificationToken
) -> UserRetrievePrivate:
    if verification.purpose != VerificationTokenPurpose.DEMO_USER_ELEVATION:
        raise InvalidVerificationPurposeError(
            incoming_purpose=verification.purpose,
            expected_purpose=VerificationTokenPurpose.DEMO_USER_ELEVATION,
        )
    user = await db.get(User, verification.user_id)
    if user is None:
        raise UserNoLongerExistsError()
    assert verification.future_email is not None

    user.is_verified = True
    user.email = verification.future_email
    user.user_role = UserRole.REGULAR
    verification.is_used = True
    await db.commit()
    return UserRetrievePrivate.model_validate(user)


async def verify_email_change_token(
    db: AsyncSession, verification: VerificationToken
) -> UserRetrievePrivate:
    if verification.purpose != VerificationTokenPurpose.EMAIL_CHANGE:
        raise InvalidVerificationPurposeError(
            incoming_purpose=verification.purpose,
            expected_purpose=VerificationTokenPurpose.EMAIL_CHANGE,
        )
    user = await db.get(User, verification.user_id)
    if user is None:
        raise UserNoLongerExistsError()
    assert verification.future_email is not None

    user.email = verification.future_email
    verification.is_used = True
    await db.commit()
    return UserRetrievePrivate.model_validate(user)


async def verify_account_deletion_token(
    db: AsyncSession, verification: VerificationToken
) -> tuple[list[str], str | None]:
    if verification.purpose != VerificationTokenPurpose.ACCOUNT_DELETION:
        raise InvalidVerificationPurposeError(
            incoming_purpose=verification.purpose,
            expected_purpose=VerificationTokenPurpose.ACCOUNT_DELETION,
        )
    user = await db.get(User, verification.user_id)
    assert user is not None
    collection_blob_names, profile_image = await delete_user_account(user, db)
    verification.is_used = True
    await db.commit()
    return collection_blob_names, profile_image

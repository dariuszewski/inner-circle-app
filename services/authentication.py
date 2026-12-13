from datetime import UTC, datetime

from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from models import RefreshToken, User
from schemas import LogoutRequest, RefreshTokenRequest
from services.exceptions import (
    InvalidRefreshTokenError,
    LoginFailedError,
    RefreshTokenExpiredError,
    RefreshTokenReuseDetectedError,
    RefreshTokenRevokedError,
    UserNoLongerExistsError,
)
from utils.auth import (
    create_access_token,
    create_refresh_token,
    hash_token,
    invalidate_refresh_token,
    invalidate_refresh_token_family,
    is_refresh_token_valid,
    verify_password,
)


async def login_for_access_token(
    db: AsyncSession, form_data: OAuth2PasswordRequestForm
) -> dict[str, str]:
    identifier = form_data.username.strip().lower()
    result = await db.execute(
        select(User).where(
            or_(
                func.lower(User.username) == identifier,
                func.lower(User.email) == identifier,
            )
        )
    )
    user = result.scalar_one_or_none()

    if not user or not verify_password(form_data.password, user.hashed_password):
        raise LoginFailedError()

    access_token = create_access_token(data={"sub": str(user.id)})
    refresh_token_raw, refresh_token_hash, family_id, expires_at = (
        create_refresh_token()
    )

    refresh_token = RefreshToken(
        user_id=user.id,
        family_id=family_id,
        token_hash=refresh_token_hash,
        expires_at=expires_at,
    )
    db.add(refresh_token)
    await db.commit()

    return {"access_token": access_token, "refresh_token": refresh_token_raw}


async def refresh_access_token(
    db: AsyncSession, refresh_request: RefreshTokenRequest
) -> dict[str, str]:

    provided_token = refresh_request.refresh_token
    token_hash = hash_token(provided_token)

    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    refresh_token_record: RefreshToken | None = result.scalar_one_or_none()

    if not refresh_token_record:
        raise InvalidRefreshTokenError()

    if not is_refresh_token_valid(refresh_token_record):
        # a token that was rotated out (replaced_at set) but never explicitly
        # revoked indicates someone is reusing an old, already-rotated token
        if (
            refresh_token_record.revoked_at is None
            and refresh_token_record.replaced_at is not None
        ):
            sibling_tokens_result = await db.execute(
                select(RefreshToken).where(
                    RefreshToken.family_id == refresh_token_record.family_id
                )
            )
            sibling_tokens = sibling_tokens_result.scalars().all()
            invalidate_refresh_token_family(sibling_tokens)
            await db.commit()
            raise RefreshTokenReuseDetectedError()

        expires_at = refresh_token_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        is_expired = expires_at <= datetime.now(UTC)

        invalidate_refresh_token(refresh_token_record)
        await db.commit()
        if is_expired:
            raise RefreshTokenExpiredError()
        raise RefreshTokenRevokedError()

    user = await db.get(User, refresh_token_record.user_id)
    if user is None:
        raise UserNoLongerExistsError()

    # mark as rotated (not revoked) so legitimate rotation isn't mistaken for reuse
    refresh_token_record.replaced_at = datetime.now(UTC)

    new_access_token = create_access_token(data={"sub": str(user.id)})
    new_refresh_token_raw, new_refresh_token_hash, family_id, new_expires_at = (
        create_refresh_token(family_id=refresh_token_record.family_id)
    )

    new_refresh_token = RefreshToken(
        user_id=user.id,
        family_id=family_id,
        token_hash=new_refresh_token_hash,
        expires_at=new_expires_at,
    )
    db.add(new_refresh_token)
    await db.commit()

    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token_raw,
    }


async def revoke_refresh_token(db: AsyncSession, logout_request: LogoutRequest) -> bool:
    provided_token = logout_request.refresh_token
    token_hash = hash_token(provided_token)

    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    )
    refresh_token_record: RefreshToken | None = result.scalar_one_or_none()

    if refresh_token_record is None:
        return False

    if logout_request.all_sessions:
        family_result = await db.execute(
            select(RefreshToken).where(
                RefreshToken.family_id == refresh_token_record.family_id
            )
        )
        family_tokens = family_result.scalars().all()
        invalidate_refresh_token_family(family_tokens)
    else:
        invalidate_refresh_token(refresh_token_record)

    await db.commit()
    return True

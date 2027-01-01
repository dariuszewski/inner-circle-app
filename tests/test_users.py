import os
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from models import (
    Collection,
    RefreshToken,
    User,
    UserCollection,
    UserRole,
    VerificationToken,
    VerificationTokenPurpose,
)
from rate_limiting import limiter
from routes import users as user_routes
from tests.conftest import (
    auth_header,
    create_test_superuser,
    create_test_user,
    get_sent_token,
    get_token_from_email_link,
    login_user,
)
from utils.auth import get_password_hash, hash_token


@pytest.mark.anyio
async def test_login_rate_limit(client: AsyncClient) -> None:
    limiter.enabled = True
    limiter.reset()
    try:
        for _ in range(5):
            response = await client.post(
                "/api/users/token",
                data={"username": "nobody", "password": "wrong"},
            )
            assert response.status_code == 401

        limited = await client.post(
            "/api/users/token",
            data={"username": "nobody", "password": "wrong"},
        )
        assert limited.status_code == 429
        assert limited.json()["detail"] == (
            "Too many requests. Please try again later."
        )
    finally:
        limiter.reset()
        limiter.enabled = False


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("username", "email", "password", "expected_status"),
    [
        (None, None, None, 401),
        (
            os.environ["SUPERUSER_USERNAME"],
            os.environ["SUPERUSER_EMAIL"],
            os.environ["SUPERUSER_PASSWORD"],
            200,
        ),
        ("regular_user", "regular@example.com", "StrongPass123!", 200),
    ],
)
async def test_get_users_responses(
    client: AsyncClient,
    db_session: AsyncSession,
    username: str | None,
    email: str | None,
    password: str | None,
    expected_status: int,
) -> None:
    headers = {}

    if username == os.environ["SUPERUSER_USERNAME"]:
        assert password is not None
        await create_test_superuser(db_session)
        token = await login_user(client, username, password)
        headers = auth_header(token["access_token"])
    elif username is not None:
        assert email is not None
        assert password is not None
        await create_test_user(client, username, email, password)
        token = await login_user(client, username, password)
        headers = auth_header(token["access_token"])

    response = await client.get("/api/users", headers=headers)

    assert response.status_code == expected_status


@pytest.mark.anyio
async def test_get_users_regular_user_only_sees_shared_collection_members(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user_a = await create_test_user(
        client, "user_a", "user_a@example.com", "StrongPass123!"
    )
    user_b = await create_test_user(
        client, "user_b", "user_b@example.com", "StrongPass123!"
    )
    await create_test_user(client, "user_c", "user_c@example.com", "StrongPass123!")

    collection = Collection(name="Shared collection")
    db_session.add(collection)
    await db_session.commit()
    await db_session.refresh(collection)

    db_session.add_all(
        [
            UserCollection(user_id=user_a["id"], collection_id=collection.id),
            UserCollection(user_id=user_b["id"], collection_id=collection.id),
        ]
    )
    await db_session.commit()

    token = await login_user(client, "user_a", "StrongPass123!")
    headers = auth_header(token["access_token"])

    response = await client.get("/api/users", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["total_items"] == 1
    assert [user["username"] for user in body["items"]] == ["user_b"]


@pytest.mark.anyio
async def test_get_user_allows_shared_collection_members_only(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user_a = await create_test_user(
        client, "user_a", "user_a@example.com", "StrongPass123!"
    )
    user_b = await create_test_user(
        client, "user_b", "user_b@example.com", "StrongPass123!"
    )
    user_c = await create_test_user(
        client, "user_c", "user_c@example.com", "StrongPass123!"
    )

    collection = Collection(name="Shared collection")
    db_session.add(collection)
    await db_session.commit()
    await db_session.refresh(collection)

    db_session.add_all(
        [
            UserCollection(user_id=user_a["id"], collection_id=collection.id),
            UserCollection(user_id=user_b["id"], collection_id=collection.id),
        ]
    )
    await db_session.commit()

    token = await login_user(client, "user_a", "StrongPass123!")
    headers = auth_header(token["access_token"])

    own_response = await client.get(f"/api/users/{user_a['id']}", headers=headers)
    assert own_response.status_code == 200

    shared_response = await client.get(f"/api/users/{user_b['id']}", headers=headers)
    assert shared_response.status_code == 200

    unshared_response = await client.get(f"/api/users/{user_c['id']}", headers=headers)
    assert unshared_response.status_code == 403


@pytest.mark.anyio
async def test_regular_user_must_verify_before_accessing_protected_endpoints(
    client: AsyncClient,
) -> None:
    register_response = await client.post(
        "/api/users/register",
        json={
            "username": "unverified_user",
            "email": "unverified_user@example.com",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    assert register_response.status_code == 201
    assert "verification_link" not in register_response.json()
    verification_token = get_sent_token("unverified_user@example.com", "verify")

    token = await login_user(client, "unverified_user", "StrongPass123!")
    headers = auth_header(token["access_token"])

    blocked_response = await client.get("/api/users/me", headers=headers)
    assert blocked_response.status_code == 403

    verify_response = await client.post(
        "/api/users/verify", json={"token": verification_token}
    )
    assert verify_response.status_code == 200

    me_response = await client.get("/api/users/me", headers=headers)
    assert me_response.status_code == 200
    body = me_response.json()
    assert body["is_verified"] is True
    assert body["user_role"] == "regular"


@pytest.mark.anyio
async def test_registration_sends_verification_and_welcome_emails(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verification_emails: list[tuple[str, str, str]] = []
    welcome_emails: list[tuple[str, str]] = []
    monkeypatch.setattr(
        user_routes,
        "send_registration_verification_email",
        lambda *args: verification_emails.append(args),
    )
    monkeypatch.setattr(
        user_routes,
        "send_welcome_email",
        lambda *args: welcome_emails.append(args),
    )

    register_response = await client.post(
        "/api/users/register",
        json={
            "username": "mail_flow_user",
            "email": "mail_flow@example.com",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )

    assert register_response.status_code == 201
    assert "verification_link" not in register_response.json()
    verification_link = verification_emails[0][2]
    assert verification_link.startswith(f"{settings.base_url}/verify#token=")
    assert verification_emails == [
        ("mail_flow@example.com", "mail_flow_user", verification_link)
    ]
    assert welcome_emails == []

    verify_response = await client.post(
        "/api/users/verify",
        json={"token": get_token_from_email_link(verification_link)},
    )

    assert verify_response.status_code == 200
    assert welcome_emails == [("mail_flow@example.com", "mail_flow_user")]


@pytest.mark.anyio
async def test_demo_user_registration_skips_verification(
    client: AsyncClient,
) -> None:
    register_response = await client.post(
        "/api/users/register",
        json={
            "username": "demo_user",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    assert register_response.status_code == 201

    token = await login_user(client, "demo_user", "StrongPass123!")
    headers = auth_header(token["access_token"])

    me_response = await client.get("/api/users/me", headers=headers)
    assert me_response.status_code == 200
    body = me_response.json()
    assert body["is_verified"] is False
    assert body["user_role"] == "demo"


@pytest.mark.anyio
async def test_demo_user_can_register_email_and_verify_it(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    elevation_emails: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        user_routes,
        "send_demo_elevation_email",
        lambda *args: elevation_emails.append(args),
    )

    register_response = await client.post(
        "/api/users/register",
        json={
            "username": "upgrading_demo",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    assert register_response.status_code == 201

    token = await login_user(client, "upgrading_demo", "StrongPass123!")
    headers = auth_header(token["access_token"])

    email_response = await client.patch(
        "/api/users/elevate-demo",
        json={"email": "upgrading_demo@example.com"},
        headers=headers,
    )
    assert email_response.status_code == 200
    assert "verification_link" not in email_response.json()
    verification_link = elevation_emails[0][2]
    verification_token = get_token_from_email_link(verification_link)
    assert elevation_emails == [
        ("upgrading_demo@example.com", "upgrading_demo", verification_link)
    ]

    still_demo_response = await client.get("/api/users/me", headers=headers)
    assert still_demo_response.status_code == 200
    assert still_demo_response.json()["user_role"] == "demo"
    assert still_demo_response.json()["is_verified"] is False

    verify_response = await client.post(
        "/api/users/verify", json={"token": verification_token}
    )
    assert verify_response.status_code == 200

    me_response = await client.get("/api/users/me", headers=headers)
    assert me_response.status_code == 200
    body = me_response.json()
    assert body["user_role"] == "regular"
    assert body["is_verified"] is True
    assert body["email"] == "upgrading_demo@example.com"


@pytest.mark.anyio
async def test_regular_user_cannot_register_demo_email(
    client: AsyncClient,
) -> None:
    await create_test_user(
        client, "already_regular", "already_regular@example.com", "StrongPass123!"
    )
    token = await login_user(client, "already_regular", "StrongPass123!")
    headers = auth_header(token["access_token"])

    response = await client.patch(
        "/api/users/elevate-demo",
        json={"email": "new_email@example.com"},
        headers=headers,
    )
    assert response.status_code == 400


@pytest.mark.anyio
async def test_expired_demo_user_loses_access_but_keeps_me_endpoint(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    register_response = await client.post(
        "/api/users/register",
        json={
            "username": "expired_demo",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    assert register_response.status_code == 201

    token = await login_user(client, "expired_demo", "StrongPass123!")
    headers = auth_header(token["access_token"])

    result = await db_session.execute(
        select(User).where(User.username == "expired_demo")
    )
    demo_user = result.scalar_one()
    demo_user.created_at = datetime.now(UTC) - timedelta(
        days=settings.demo_allowed_days + 1
    )
    await db_session.commit()

    me_response = await client.get("/api/users/me", headers=headers)
    assert me_response.status_code == 200

    users_response = await client.get("/api/users", headers=headers)
    assert users_response.status_code == 403


@pytest.mark.anyio
async def test_regular_user_normal_registration_flow(
    client: AsyncClient,
) -> None:
    register_response = await client.post(
        "/api/users/register",
        json={
            "username": "flow_user",
            "email": "flow_user@example.com",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    assert register_response.status_code == 201
    assert "verification_link" not in register_response.json()
    verification_token = get_sent_token("flow_user@example.com", "verify")

    verify_response = await client.post(
        "/api/users/verify", json={"token": verification_token}
    )
    assert verify_response.status_code == 200

    token = await login_user(client, "flow_user", "StrongPass123!")
    headers = auth_header(token["access_token"])

    me_response = await client.get("/api/users/me", headers=headers)
    assert me_response.status_code == 200
    body = me_response.json()
    assert body["username"] == "flow_user"
    assert body["email"] == "flow_user@example.com"
    assert body["is_verified"] is True
    assert body["user_role"] == "regular"


@pytest.mark.anyio
@pytest.mark.parametrize(
    (
        "username",
        "email",
        "seed_conflict",
        "expected_status",
        "expected_detail",
        "expect_verification_email",
    ),
    [
        (
            "new_user",
            "new_user@example.com",
            False,
            201,
            "Registration successful. Please verify your account.",
            True,
        ),
        (
            "new_demo_user",
            None,
            False,
            201,
            "Successfully registered as a demo user.",
            False,
        ),
        (
            "race_user",
            "race_user@example.com",
            True,
            409,
            "Username or email already exists.",
            False,
        ),
    ],
)
async def test_register_responses(
    client: AsyncClient,
    db_session: AsyncSession,
    username: str,
    email: str | None,
    seed_conflict: bool,
    expected_status: int,
    expected_detail: str,
    expect_verification_email: bool,
) -> None:
    if seed_conflict:
        assert email is not None
        db_session.add(
            User(
                username=username,
                email=email,
                hashed_password=get_password_hash("StrongPass123!"),
            )
        )
        await db_session.commit()

    payload: dict[str, str] = {
        "username": username,
        "password": "StrongPass123!",
        "password2": "StrongPass123!",
    }
    if email is not None:
        payload["email"] = email

    response = await client.post("/api/users/register", json=payload)

    assert response.status_code == expected_status
    body = response.json()
    assert body["detail"] == expected_detail
    assert "verification_link" not in body
    if expected_status != 201:
        return
    if expect_verification_email:
        assert email is not None
        assert get_sent_token(email, "verify")
    else:
        assert email is None


@pytest.mark.anyio
async def test_register_demo_email_existing_email_returns_409(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    existing_user = User(
        username="email_owner",
        email="taken@example.com",
        hashed_password=get_password_hash("StrongPass123!"),
        is_verified=True,
    )
    db_session.add(existing_user)
    await db_session.commit()

    register_response = await client.post(
        "/api/users/register",
        json={
            "username": "race_demo",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    assert register_response.status_code == 201

    token = await login_user(client, "race_demo", "StrongPass123!")
    headers = auth_header(token["access_token"])

    response = await client.patch(
        "/api/users/elevate-demo",
        json={"email": "taken@example.com"},
        headers=headers,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Email already in use."


@pytest.mark.anyio
async def test_verify_registration_invalid_token_returns_400(
    client: AsyncClient,
) -> None:
    path_token_response = await client.get("/api/users/verify/not-a-real-token")
    assert path_token_response.status_code == 404

    response = await client.post(
        "/api/users/verify", json={"token": "not-a-real-token"}
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid or expired verification link."


@pytest.mark.anyio
async def test_update_user(
    client: AsyncClient,
    mock_s3_client: AsyncMock,
) -> None:
    await create_test_user(
        client,
        "user",
        "user@example.com",
        "StrongPass123!",
    )

    token = await login_user(
        client,
        "user",
        "StrongPass123!",
    )

    headers = auth_header(token["access_token"])

    response = await client.patch(
        "/api/users/update",
        data={"username": "updated_user"},
        files={
            "profile_image": (
                "avatar.jpg",
                b"fake-image-bytes",
                "image/jpeg",
            )
        },
        headers=headers,
    )

    assert response.status_code == 200

    mock_s3_client.put_object.assert_awaited_once()

    me_response = await client.get(
        "/api/users/me",
        headers=headers,
    )

    assert me_response.json()["username"] == "updated_user"
    assert me_response.json()["profile_image_url"] is not None


@pytest.mark.anyio
async def test_update_user_rejects_short_username(client: AsyncClient) -> None:
    await create_test_user(
        client, "short_user", "short_user@example.com", "StrongPass123!"
    )
    token = await login_user(client, "short_user", "StrongPass123!")
    headers = auth_header(token["access_token"])

    response = await client.patch(
        "/api/users/update", data={"username": "ab"}, headers=headers
    )
    assert response.status_code == 422

    me_response = await client.get("/api/users/me", headers=headers)
    assert me_response.status_code == 200
    assert me_response.json()["username"] == "short_user"


@pytest.mark.anyio
async def test_change_email_same_as_current_email(client: AsyncClient) -> None:
    await create_test_user(
        client, "email_user", "email_user@example.com", "StrongPass123!"
    )
    token = await login_user(client, "email_user", "StrongPass123!")
    headers = auth_header(token["access_token"])

    response = await client.post(
        "/api/users/change-email",
        json={"email": "email_user@example.com"},
        headers=headers,
    )

    assert response.status_code == 400
    assert (
        response.json()["detail"]
        == "New email cannot be the same as the current email."
    )


@pytest.mark.anyio
async def test_change_email_happy_path(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verification_emails: list[tuple[str, str, str, int]] = []
    change_notices: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        user_routes,
        "send_email_change_verification_email",
        lambda *args: verification_emails.append(args),
    )
    monkeypatch.setattr(
        user_routes,
        "send_email_change_notice",
        lambda *args: change_notices.append(args),
    )

    await create_test_user(
        client, "email_user2", "email_user2@example.com", "StrongPass123!"
    )
    token = await login_user(client, "email_user2", "StrongPass123!")
    headers = auth_header(token["access_token"])

    response = await client.post(
        "/api/users/change-email",
        json={"email": "new_email_user2@example.com"},
        headers=headers,
    )

    assert response.status_code == 200
    assert "verification_link" not in response.json()
    verification_link = verification_emails[0][2]
    assert verification_emails == [
        (
            "new_email_user2@example.com",
            "email_user2",
            verification_link,
            settings.verification_token_expire_hours,
        )
    ]
    assert change_notices == [
        (
            "email_user2@example.com",
            "email_user2",
            "new_email_user2@example.com",
        )
    ]

    verify_response = await client.post(
        "/api/users/verify",
        json={"token": get_token_from_email_link(verification_link)},
    )
    assert verify_response.status_code == 200
    assert verify_response.json()["detail"] == "Email changed successfully."

    me_response = await client.get("/api/users/me", headers=headers)
    assert me_response.json()["email"] == "new_email_user2@example.com"


@pytest.mark.anyio
async def test_request_password_reset_unknown_email_returns_generic_response(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_emails: list[tuple[str, str, str, int]] = []
    monkeypatch.setattr(
        user_routes,
        "send_password_reset_email",
        lambda *args: reset_emails.append(args),
    )

    response = await client.post(
        "/api/users/reset-password", json={"email": "nobody@example.com"}
    )

    assert response.status_code == 200
    assert "verification_link" not in response.json()
    assert reset_emails == []


@pytest.mark.anyio
async def test_request_password_reset_happy_path(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_emails: list[tuple[str, str, str, int]] = []
    monkeypatch.setattr(
        user_routes,
        "send_password_reset_email",
        lambda *args: reset_emails.append(args),
    )

    await create_test_user(
        client, "reset_user", "reset_user@example.com", "StrongPass123!"
    )

    response = await client.post(
        "/api/users/reset-password", json={"email": "RESET_USER@example.com"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["detail"] == (
        "If an account exists for this email, a reset link has been sent."
    )
    assert "verification_link" not in body
    reset_link = reset_emails[0][2]
    assert reset_emails == [
        (
            "reset_user@example.com",
            "reset_user",
            reset_link,
            settings.verification_token_expire_hours,
        )
    ]

    token = await db_session.scalar(
        select(VerificationToken).where(
            VerificationToken.purpose == VerificationTokenPurpose.PASSWORD_RESET
        )
    )
    assert token is not None
    assert token.current_email == "reset_user@example.com"


@pytest.mark.anyio
async def test_verify_registration_token_cannot_be_reused(
    client: AsyncClient,
) -> None:
    register_response = await client.post(
        "/api/users/register",
        json={
            "username": "verify_reuse_user",
            "email": "verify_reuse_user@example.com",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    assert "verification_link" not in register_response.json()
    verification_token = get_sent_token("verify_reuse_user@example.com", "verify")

    first_verify = await client.post(
        "/api/users/verify", json={"token": verification_token}
    )
    assert first_verify.status_code == 200
    assert first_verify.json()["detail"] == "Account verified successfully."

    second_verify = await client.post(
        "/api/users/verify", json={"token": verification_token}
    )
    assert second_verify.status_code == 400
    assert second_verify.json()["detail"] == "Invalid or expired verification link."


@pytest.mark.anyio
async def test_verify_demo_elevation_happy_path(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    register_response = await client.post(
        "/api/users/register",
        json={
            "username": "demo_user",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    assert register_response.status_code == 201

    token = await login_user(client, "demo_user", "StrongPass123!")
    headers = auth_header(token["access_token"])

    elevate_response = await client.patch(
        "/api/users/elevate-demo",
        json={"email": "elevated_demo_user@example.com"},
        headers=headers,
    )
    assert elevate_response.status_code == 200
    assert "verification_link" not in elevate_response.json()
    verification_token = get_sent_token("elevated_demo_user@example.com", "verify")

    verify_response = await client.post(
        "/api/users/verify", json={"token": verification_token}
    )
    assert verify_response.status_code == 200
    assert verify_response.json()["detail"] == "Account elevated successfully."

    user = await db_session.scalar(select(User).where(User.username == "demo_user"))
    assert user is not None
    assert user.is_verified is True
    assert user.email == "elevated_demo_user@example.com"
    assert user.user_role == UserRole.REGULAR


@pytest.mark.anyio
async def test_verify_email_change_token_cannot_be_reused(
    client: AsyncClient,
) -> None:
    await create_test_user(
        client, "email_reuse_user", "email_reuse_user@example.com", "StrongPass123!"
    )
    token = await login_user(client, "email_reuse_user", "StrongPass123!")
    headers = auth_header(token["access_token"])

    change_response = await client.post(
        "/api/users/change-email",
        json={"email": "new_email_reuse_user@example.com"},
        headers=headers,
    )
    assert "verification_link" not in change_response.json()
    verification_token = get_sent_token("new_email_reuse_user@example.com", "verify")

    first_verify = await client.post(
        "/api/users/verify", json={"token": verification_token}
    )
    assert first_verify.status_code == 200

    second_verify = await client.post(
        "/api/users/verify", json={"token": verification_token}
    )
    assert second_verify.status_code == 400
    assert second_verify.json()["detail"] == "Invalid or expired verification link."


@pytest.mark.anyio
async def test_confirm_password_reset_happy_path(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    change_notices: list[tuple[str, str]] = []
    monkeypatch.setattr(
        user_routes,
        "send_password_changed_email",
        lambda *args: change_notices.append(args),
    )

    await create_test_user(
        client, "reset_verify_user", "reset_verify_user@example.com", "StrongPass123!"
    )
    old_tokens = await login_user(client, "reset_verify_user", "StrongPass123!")

    reset_response = await client.post(
        "/api/users/reset-password", json={"email": "reset_verify_user@example.com"}
    )
    assert reset_response.status_code == 200
    assert "verification_link" not in reset_response.json()
    raw_token = get_sent_token("reset_verify_user@example.com", "reset")

    confirm_response = await client.post(
        "/api/users/reset-password/confirm",
        json={
            "token": raw_token,
            "password": "NewStrongPass456!",
            "password2": "NewStrongPass456!",
        },
    )

    assert confirm_response.status_code == 200
    assert confirm_response.json()["detail"] == "Password reset successfully."
    assert change_notices == [("reset_verify_user@example.com", "reset_verify_user")]

    old_login = await client.post(
        "/api/users/token",
        data={"username": "reset_verify_user", "password": "StrongPass123!"},
    )
    assert old_login.status_code == 401

    refresh_response = await client.post(
        "/api/users/refresh",
        json={"refresh_token": old_tokens["refresh_token"]},
    )
    assert refresh_response.status_code == 401

    new_login = await client.post(
        "/api/users/token",
        data={"username": "reset_verify_user", "password": "NewStrongPass456!"},
    )
    assert new_login.status_code == 200

    reused = await client.post(
        "/api/users/reset-password/confirm",
        json={
            "token": raw_token,
            "password": "AnotherPass789!",
            "password2": "AnotherPass789!",
        },
    )
    assert reused.status_code == 400


@pytest.mark.anyio
async def test_confirm_password_reset_invalid_token_returns_400(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/users/reset-password/confirm",
        json={
            "token": "not-a-real-token",
            "password": "NewStrongPass456!",
            "password2": "NewStrongPass456!",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid or expired reset link."


@pytest.mark.anyio
async def test_confirm_password_reset_mismatched_passwords_returns_422(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/users/reset-password/confirm",
        json={
            "token": "whatever",
            "password": "NewStrongPass456!",
            "password2": "DifferentPass789!",
        },
    )

    assert response.status_code == 422


@pytest.mark.anyio
async def test_refresh_invalid_token_returns_401(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/users/refresh",
        json={"refresh_token": "not-a-real-refresh-token"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid refresh token."


@pytest.mark.anyio
async def test_refresh_access_token_not_found_returns_401(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/users/refresh",
        json={"refresh_token": "not-a-real-refresh-token"},
    )

    assert response.status_code == 401


@pytest.mark.anyio
async def test_refresh_access_token_is_expired_returns_401(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_test_user(
        client, "refresh_user", "refresh_user@example.com", "StrongPass123!"
    )
    tokens = await login_user(client, "refresh_user", "StrongPass123!")

    refresh_token_object = await db_session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_token(tokens["refresh_token"])
        )
    )
    assert refresh_token_object is not None

    # artificially expire the refresh token for testing
    refresh_token_object.expires_at = datetime.now(UTC) - timedelta(minutes=1)

    await db_session.commit()
    await db_session.refresh(refresh_token_object)

    response = await client.post(
        "/api/users/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Refresh token has expired."


@pytest.mark.anyio
async def test_refresh_access_token_is_revoked_returns_401(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_test_user(
        client, "refresh_user", "refresh_user@example.com", "StrongPass123!"
    )
    tokens = await login_user(client, "refresh_user", "StrongPass123!")

    refresh_token_object = await db_session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_token(tokens["refresh_token"])
        )
    )
    assert refresh_token_object is not None

    # artificially expire the refresh token for testing
    refresh_token_object.revoked_at = datetime.now(UTC) - timedelta(minutes=1)

    await db_session.commit()
    await db_session.refresh(refresh_token_object)

    response = await client.post(
        "/api/users/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Refresh token has been revoked."


@pytest.mark.anyio
async def test_refresh_access_family_reused_invdalidates_all_tokens(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_test_user(
        client, "refresh_user", "refresh_user@example.com", "StrongPass123!"
    )
    tokens = await login_user(client, "refresh_user", "StrongPass123!")

    # rotate the refresh token a couple of times to build up a natural token
    # family, then reuse an already-rotated token to trigger reuse detection
    first_refresh_token = tokens["refresh_token"]

    second_response = await client.post(
        "/api/users/refresh", json={"refresh_token": first_refresh_token}
    )
    assert second_response.status_code == 200
    second_refresh_token = second_response.json()["refresh_token"]

    third_response = await client.post(
        "/api/users/refresh", json={"refresh_token": second_refresh_token}
    )
    assert third_response.status_code == 200
    third_refresh_token = third_response.json()["refresh_token"]

    reuse_response = await client.post(
        "/api/users/refresh", json={"refresh_token": first_refresh_token}
    )
    assert reuse_response.status_code == 401
    assert (
        reuse_response.json()["detail"]
        == "Refresh token reuse detected; family invalidated."
    )

    family_tokens_result = await db_session.execute(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_token(third_refresh_token)
        )
    )
    third_token_record = family_tokens_result.scalar_one()

    family_tokens_result = await db_session.execute(
        select(RefreshToken).where(
            RefreshToken.family_id == third_token_record.family_id
        )
    )
    family_tokens = family_tokens_result.scalars().all()
    assert len(family_tokens) == 3
    assert all(token.revoked_at is not None for token in family_tokens)

    # the previously valid third token should now be rejected too
    blocked_response = await client.post(
        "/api/users/refresh", json={"refresh_token": third_refresh_token}
    )
    assert blocked_response.status_code == 401


@pytest.mark.anyio
async def test_refresh_access_token_deleted_user_returns_401(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user = await create_test_user(
        client, "deleted_user", "deleted_user@example.com", "StrongPass123!"
    )
    tokens = await login_user(client, "deleted_user", "StrongPass123!")

    # SQLite foreign keys aren't enforced in tests, so deleting the user
    # leaves the refresh token behind, simulating a truly deleted account
    user_record = await db_session.get(User, user["id"])
    assert user_record is not None
    await db_session.delete(user_record)
    await db_session.commit()

    response = await client.post(
        "/api/users/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "User no longer exists."


@pytest.mark.anyio
async def test_logout_unknown_refresh_token_returns_already_invalid_message(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/users/logout",
        json={
            "refresh_token": "not-a-real-refresh-token",
            "all_sessions": False,
        },
    )

    assert response.status_code == 200
    assert response.json()["detail"] == "Refresh token already invalid or not found."


@pytest.mark.anyio
async def test_logout_revokes_single_refresh_token(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_test_user(
        client,
        "logout_user",
        "logout_user@example.com",
        "StrongPass123!",
    )

    tokens = await login_user(
        client,
        "logout_user",
        "StrongPass123!",
    )

    refresh_token_raw = tokens["refresh_token"]

    refresh_token_record = await db_session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_token(refresh_token_raw)
        )
    )

    assert refresh_token_record is not None
    assert refresh_token_record.revoked_at is None

    response = await client.post(
        "/api/users/logout",
        json={
            "refresh_token": refresh_token_raw,
            "all_sessions": False,
        },
    )

    assert response.status_code == 200
    assert response.json()["detail"] == "Refresh token revoked."

    await db_session.refresh(refresh_token_record)

    assert refresh_token_record.revoked_at is not None


@pytest.mark.anyio
async def test_logout_all_sessions_revokes_refresh_token_family(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_test_user(
        client,
        "family_logout_user",
        "family_logout_user@example.com",
        "StrongPass123!",
    )

    tokens = await login_user(
        client,
        "family_logout_user",
        "StrongPass123!",
    )

    first_refresh_token = tokens["refresh_token"]

    refresh_response = await client.post(
        "/api/users/refresh",
        json={"refresh_token": first_refresh_token},
    )

    assert refresh_response.status_code == 200

    second_refresh_token = refresh_response.json()["refresh_token"]

    second_token_record = await db_session.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == hash_token(second_refresh_token)
        )
    )

    assert second_token_record is not None

    family_id = second_token_record.family_id

    family_tokens_before = (
        (
            await db_session.execute(
                select(RefreshToken).where(RefreshToken.family_id == family_id)
            )
        )
        .scalars()
        .all()
    )

    assert len(family_tokens_before) == 2

    response = await client.post(
        "/api/users/logout",
        json={
            "refresh_token": second_refresh_token,
            "all_sessions": True,
        },
    )

    assert response.status_code == 200
    assert response.json()["detail"] == "Refresh token revoked."

    family_tokens_after = (
        (
            await db_session.execute(
                select(RefreshToken).where(RefreshToken.family_id == family_id)
            )
        )
        .scalars()
        .all()
    )

    assert len(family_tokens_after) == 2
    assert all(token.revoked_at is not None for token in family_tokens_after)


@pytest.mark.anyio
async def test_account_deletion_happy_path(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_test_user(
        client, "deletion_user", "deletion_user@example.com", "StrongPass123!"
    )
    token = await login_user(client, "deletion_user", "StrongPass123!")
    headers = auth_header(token["access_token"])

    response = await client.post("/api/users/account-deletion", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["detail"] == (
        "A confirmation email was sent to your account email address."
    )
    assert "verification_link" not in body
    verification_token = get_sent_token("deletion_user@example.com", "verify")

    verify_response = await client.post(
        "/api/users/verify", json={"token": verification_token}
    )
    assert verify_response.status_code == 200
    assert verify_response.json()["detail"] == "Account deleted successfully."

    deleted_user = await db_session.get(User, user["id"])
    assert deleted_user is None

    login_response = await client.post(
        "/api/users/token",
        data={"username": "deletion_user", "password": "StrongPass123!"},
    )
    assert login_response.status_code == 401


@pytest.mark.anyio
async def test_account_deletion_requires_authentication(
    client: AsyncClient,
) -> None:
    response = await client.post("/api/users/account-deletion")

    assert response.status_code == 401


@pytest.mark.anyio
@pytest.mark.parametrize("expired", [False, True])
async def test_demo_account_deletion_is_immediate(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    expired: bool,
) -> None:
    await client.post(
        "/api/users/register",
        json={
            "username": f"delete_demo_{expired}",
            "password": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    token = await login_user(client, f"delete_demo_{expired}", "StrongPass123!")
    headers = auth_header(token["access_token"])
    user = await db_session.scalar(
        select(User).where(User.username == f"delete_demo_{expired}")
    )
    assert user is not None
    if expired:
        user.created_at = datetime.now(UTC) - timedelta(
            days=settings.demo_allowed_days + 1
        )
        await db_session.commit()

    email = AsyncMock()
    monkeypatch.setattr(user_routes, "send_account_deletion_email", email)
    response = await client.post("/api/users/account-deletion", headers=headers)

    assert response.status_code == 200
    assert response.json()["detail"] == "Account deleted successfully."
    assert await db_session.get(User, user.id) is None
    email.assert_not_called()


@pytest.mark.anyio
async def test_verify_account_deletion_token_cannot_be_reused(
    client: AsyncClient,
) -> None:
    await create_test_user(
        client,
        "deletion_reuse_user",
        "deletion_reuse_user@example.com",
        "StrongPass123!",
    )
    token = await login_user(client, "deletion_reuse_user", "StrongPass123!")
    headers = auth_header(token["access_token"])

    delete_response = await client.post("/api/users/account-deletion", headers=headers)
    assert "verification_link" not in delete_response.json()
    verification_token = get_sent_token("deletion_reuse_user@example.com", "verify")

    first_verify = await client.post(
        "/api/users/verify", json={"token": verification_token}
    )
    assert first_verify.status_code == 200
    assert first_verify.json()["detail"] == "Account deleted successfully."

    second_verify = await client.post(
        "/api/users/verify", json={"token": verification_token}
    )
    assert second_verify.status_code == 400
    assert second_verify.json()["detail"] == "Invalid or expired verification link."

import os
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

import routes.chat as chat_routes
from database import get_db
from main import app
from models import Chat, Collection, Message, User, UserCollection, UserRole
from services.chat_connections import connections
from services.collections import leave_collection_and_list_blob_names
from services.users import delete_user_account
from tests.conftest import (
    auth_header,
    create_test_superuser,
    create_test_user,
    login_user,
)


@pytest.mark.anyio
async def test_account_deletion_removes_the_users_chat_data(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    leaver, stayer = [
        await create_test_user(client, name, f"{name}@example.com", "StrongPass123!")
        for name in ("leaver", "stayer")
    ]
    collection = Collection(name="Shared")
    db_session.add(collection)
    await db_session.flush()
    db_session.add_all(
        [
            UserCollection(user_id=member["id"], collection_id=collection.id)
            for member in (leaver, stayer)
        ]
    )
    group = Chat(collection_id=collection.id)
    direct = Chat(direct_key=f"{leaver['id']}:{stayer['id']}")
    db_session.add_all([group, direct])
    await db_session.flush()
    kept = Message(chat_id=group.id, sender_id=stayer["id"], content="stays")
    db_session.add(kept)
    await db_session.flush()
    removed = Message(chat_id=group.id, sender_id=leaver["id"], content="goes")
    db_session.add(removed)
    await db_session.flush()
    group.last_message_id = removed.id
    await db_session.commit()
    group_id, kept_id = group.id, kept.id

    user = await db_session.get(User, leaver["id"])
    assert user is not None
    await delete_user_account(user, db_session)
    await db_session.commit()

    assert (await db_session.scalars(select(Chat.id))).all() == [group_id]
    assert (await db_session.scalars(select(Message.id))).all() == [kept_id]
    assert await db_session.scalar(select(Chat.last_message_id)) == kept_id


@pytest.mark.anyio
async def test_leaving_a_collection_detaches_the_sender_from_group_messages(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    leaver, stayer = [
        await create_test_user(client, name, f"{name}@example.com", "StrongPass123!")
        for name in ("leaver", "stayer")
    ]
    collections = [Collection(name="Left"), Collection(name="Kept")]
    db_session.add_all(collections)
    await db_session.flush()
    db_session.add_all(
        [
            UserCollection(user_id=member["id"], collection_id=collection.id)
            for collection in collections
            for member in (leaver, stayer)
        ]
    )
    chats = [Chat(collection_id=collection.id) for collection in collections]
    db_session.add_all(chats)
    await db_session.flush()
    db_session.add_all(
        [
            Message(chat_id=chat.id, sender_id=member["id"], content="hi")
            for chat in chats
            for member in (leaver, stayer)
        ]
    )
    await db_session.commit()

    await leave_collection_and_list_blob_names(
        collections[0].id, db=db_session, current_user_id=leaver["id"]
    )

    senders = await db_session.scalars(select(Message.sender_id).order_by(Message.id))
    assert senders.all() == [None, stayer["id"], leaver["id"], stayer["id"]]


@pytest.mark.anyio
async def test_deleting_a_collection_removes_its_group_chat(
    test_engine: AsyncEngine,
    setup_database: None,
) -> None:
    async with test_engine.connect() as connection:
        # SQLite only applies cascades when this is set outside a transaction.
        await connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        await connection.commit()
        async with AsyncSession(connection, expire_on_commit=False) as db_session:
            user = await create_test_superuser(db_session)
            collection = Collection(name="Doomed")
            db_session.add(collection)
            await db_session.flush()
            chat = Chat(collection_id=collection.id)
            db_session.add(chat)
            await db_session.flush()
            message = Message(chat_id=chat.id, sender_id=user.id, content="bye")
            db_session.add(message)
            await db_session.flush()
            chat.last_message_id = message.id
            await db_session.commit()

            await db_session.delete(collection)
            await db_session.commit()

            assert (await db_session.scalars(select(Chat.id))).all() == []
            assert (await db_session.scalars(select(Message.id))).all() == []


@pytest.mark.anyio
async def test_chat_contacts_are_unique_shared_collection_members(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    users = {
        name: await create_test_user(
            client, name, f"{name}@example.com", "StrongPass123!"
        )
        for name in ("mia", "zed", "amy", "stranger")
    }
    collections = [Collection(name="First"), Collection(name="Second")]
    db_session.add_all(collections)
    await db_session.flush()
    db_session.add_all(
        [
            UserCollection(user_id=users[name]["id"], collection_id=collection.id)
            for collection in collections
            for name in ("mia", "zed", "amy")
        ]
    )
    await db_session.commit()
    token = await login_user(client, "mia", "StrongPass123!")

    response = await client.get(
        "/api/chat/contacts", headers=auth_header(token["access_token"])
    )

    assert response.status_code == 200
    assert [user["username"] for user in response.json()] == ["amy", "zed"]
    assert "email" not in response.json()[0]


@pytest.mark.anyio
async def test_chat_contacts_give_admins_no_extra_access(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_test_user(client, "other", "other@example.com", "StrongPass123!")
    await create_test_superuser(db_session)
    token = await login_user(
        client, os.environ["SUPERUSER_USERNAME"], os.environ["SUPERUSER_PASSWORD"]
    )

    response = await client.get(
        "/api/chat/contacts", headers=auth_header(token["access_token"])
    )

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.anyio
async def test_chat_contacts_require_authentication(client: AsyncClient) -> None:
    response = await client.get("/api/chat/contacts")

    assert response.status_code == 401


async def _create_members(
    client: AsyncClient, db_session: AsyncSession
) -> tuple[Collection, dict[str, dict], dict[str, dict[str, str]]]:
    """amy and bob share a collection; eve is outside it."""
    users, headers = {}, {}
    for name in ("amy", "bob", "eve"):
        users[name] = await create_test_user(
            client, name, f"{name}@example.com", "StrongPass123!"
        )
        token = await login_user(client, name, "StrongPass123!")
        headers[name] = auth_header(token["access_token"])
    collection = Collection(name="Shared")
    db_session.add(collection)
    await db_session.flush()
    db_session.add_all(
        [
            UserCollection(user_id=users[name]["id"], collection_id=collection.id)
            for name in ("amy", "bob")
        ]
    )
    await db_session.commit()
    return collection, users, headers


@pytest.mark.anyio
async def test_direct_messages_are_pushed_and_tracked_as_unread(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, users, headers = await _create_members(client, db_session)
    amy, bob = users["amy"]["id"], users["bob"]["id"]
    push = AsyncMock()
    monkeypatch.setattr(connections, "send", push)

    sent = await client.post(
        f"/api/chat/users/{bob}/messages",
        json={"content": "  hi  "},
        headers=headers["amy"],
    )

    assert sent.status_code == 201
    assert sent.json()["content"] == "hi"
    assert {
        (call.args[0], call.args[1]["target_id"]) for call in push.await_args_list
    } == {(amy, bob), (bob, amy)}

    async def unread(name: str) -> list[int]:
        response = await client.get("/api/chat/unread", headers=headers[name])
        return cast(list[int], response.json()["user_ids"])

    assert await unread("amy") == []
    assert await unread("bob") == [amy]

    history = await client.get(
        f"/api/chat/users/{amy}/messages", headers=headers["bob"]
    )
    assert [m["sender_username"] for m in history.json()["messages"]] == ["amy"]
    assert history.json()["can_send"] is True

    response = await client.post(
        f"/api/chat/users/{amy}/read",
        json={"message_id": sent.json()["id"]},
        headers=headers["bob"],
    )
    assert response.status_code == 204
    assert await unread("bob") == []


@pytest.mark.anyio
async def test_chat_access_follows_collection_membership(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    collection, users, headers = await _create_members(client, db_session)
    amy, bob, eve = (users[name]["id"] for name in ("amy", "bob", "eve"))
    group = f"/api/chat/collections/{collection.id}/messages"
    direct = f"/api/chat/users/{bob}/messages"
    body = {"content": "hi"}

    for url in (group, direct):
        assert (await client.get(url, headers=headers["eve"])).status_code == 404
        response = await client.post(url, json=body, headers=headers["eve"])
        assert response.status_code == 404
        response = await client.post(url, json=body, headers=headers["amy"])
        assert response.status_code == 201
    assert eve not in (amy, bob)

    await leave_collection_and_list_blob_names(
        collection.id, db=db_session, current_user_id=bob
    )

    assert (await client.get(group, headers=headers["bob"])).status_code == 404
    old = await client.get(direct, headers=headers["amy"])
    assert old.json()["can_send"] is False
    assert len(old.json()["messages"]) == 1
    response = await client.post(direct, json=body, headers=headers["amy"])
    assert response.status_code == 403


def test_chat_socket_rejects_a_bad_token() -> None:
    app.dependency_overrides[get_db] = lambda: AsyncMock()
    try:
        with TestClient(app).websocket_connect("/api/chat/ws") as socket:
            socket.send_text("not-a-token")
            with pytest.raises(WebSocketDisconnect) as closed:
                socket.receive_json()
    finally:
        app.dependency_overrides.clear()

    assert closed.value.code == 1008


def test_chat_socket_registers_an_authenticated_user(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = SimpleNamespace(id=42, user_role=UserRole.REGULAR)
    monkeypatch.setattr(chat_routes, "get_current_user", AsyncMock(return_value=user))
    app.dependency_overrides[get_db] = lambda: AsyncMock()
    try:
        with TestClient(app).websocket_connect("/api/chat/ws") as socket:
            socket.send_text("token")
            assert socket.receive_json() == {"type": "ready"}
            assert 42 in connections._sockets
    finally:
        app.dependency_overrides.clear()

    assert 42 not in connections._sockets

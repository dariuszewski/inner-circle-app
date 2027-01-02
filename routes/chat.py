import asyncio
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

import services.chat as chat_service
from database import get_db
from dependencies.auth import get_current_active_user, get_current_user
from schemas import (
    ChatHistory,
    ChatMessageCreate,
    ChatMessageRead,
    ChatReadUpdate,
    ChatUnread,
    UserRetrievePrivate,
    UserRetrievePublic,
)
from services.chat_connections import connections

AUTH_TIMEOUT_SECONDS = 10

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/contacts")
async def get_chat_contacts(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_active_user)],
) -> list[UserRetrievePublic]:
    users = await chat_service.list_chat_contacts(db, current_user.id)
    return [UserRetrievePublic.model_validate(user) for user in users]


@router.get("/unread")
async def get_unread_chats(
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_active_user)],
) -> ChatUnread:
    return await chat_service.list_unread(db, current_user.id)


@router.get("/{kind}/{target_id}/messages")
async def get_messages(
    kind: chat_service.ChatKind,
    target_id: int,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_active_user)],
    before: Annotated[int | None, Query(ge=1)] = None,
) -> ChatHistory:
    return await chat_service.list_messages(
        db, current_user.id, kind, target_id, before
    )


@router.post("/{kind}/{target_id}/messages", status_code=status.HTTP_201_CREATED)
async def post_message(
    kind: chat_service.ChatKind,
    target_id: int,
    body: ChatMessageCreate,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_active_user)],
) -> ChatMessageRead:
    message, recipient_ids = await chat_service.send_message(
        db, current_user, kind, target_id, body.content
    )
    for user_id in recipient_ids:
        # For a one-to-one chat the target is whoever is on the other side.
        other_id = current_user.id if user_id != current_user.id else target_id
        background_tasks.add_task(
            connections.send,
            user_id,
            {
                "type": "message",
                "kind": kind,
                "target_id": target_id if kind == "collections" else other_id,
                "message": message.model_dump(mode="json"),
            },
        )
    return message


@router.post("/{kind}/{target_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_chat_read(
    kind: chat_service.ChatKind,
    target_id: int,
    body: ChatReadUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    current_user: Annotated[UserRetrievePrivate, Depends(get_current_active_user)],
) -> None:
    await chat_service.mark_read(db, current_user.id, kind, target_id, body.message_id)


@router.websocket("/ws")
async def chat_socket(
    websocket: WebSocket,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Push new messages. The first frame from the client is its access token."""
    await websocket.accept()
    try:
        token = await asyncio.wait_for(websocket.receive_text(), AUTH_TIMEOUT_SECONDS)
        user = await get_current_active_user(await get_current_user(token, db))
    except WebSocketDisconnect:
        return
    except (TimeoutError, HTTPException, KeyError):  # KeyError: binary frame
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    finally:
        # Don't hold a database connection for as long as the socket is open.
        await db.close()

    connections.add(user.id, websocket)
    try:
        await websocket.send_json({"type": "ready"})
        while (await websocket.receive())["type"] != "websocket.disconnect":
            pass
    except WebSocketDisconnect:
        pass
    finally:
        connections.remove(user.id, websocket)

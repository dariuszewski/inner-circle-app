from collections.abc import Sequence
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from models import Chat, Message, User, UserChat, UserCollection
from schemas import ChatHistory, ChatMessageRead, ChatUnread, UserRetrievePublic

PAGE_SIZE = 50

# What the other side of a chat is: a person or a collection.
ChatKind = Literal["users", "collections"]


def _direct_key(user_id: int, other_id: int) -> str:
    return f"{min(user_id, other_id)}:{max(user_id, other_id)}"


def _contact_ids(user_id: int) -> Select[tuple[int]]:
    own_collections = select(UserCollection.collection_id).where(
        UserCollection.user_id == user_id
    )
    return select(UserCollection.user_id).where(
        UserCollection.collection_id.in_(own_collections),
        UserCollection.user_id != user_id,
    )


async def _find_chat(
    db: AsyncSession,
    user_id: int,
    kind: ChatKind,
    target_id: int,
) -> tuple[Chat | None, bool]:
    """Return the chat (if started) and whether the user may write to it.

    Raises 404 when the user has no access at all.
    """
    not_found = HTTPException(
        status_code=status.HTTP_404_NOT_FOUND, detail="Chat not found."
    )
    if kind == "collections":
        if await db.get(UserCollection, (user_id, target_id)) is None:
            raise not_found
        chat = await db.scalar(select(Chat).where(Chat.collection_id == target_id))
        return chat, True

    if target_id == user_id:
        raise not_found
    chat = await db.scalar(
        select(Chat).where(Chat.direct_key == _direct_key(user_id, target_id))
    )
    shared = await db.scalar(
        _contact_ids(user_id).where(UserCollection.user_id == target_id).limit(1)
    )
    # An old conversation stays readable after the last shared collection is gone.
    if shared is None and chat is None:
        raise not_found
    return chat, shared is not None


async def _advance_read(
    db: AsyncSession, user_id: int, chat_id: int, message_id: int
) -> None:
    read = await db.get(UserChat, (user_id, chat_id))
    if read is None:
        try:
            async with db.begin_nested():
                db.add(
                    UserChat(
                        user_id=user_id,
                        chat_id=chat_id,
                        last_read_message_id=message_id,
                    )
                )
        except IntegrityError:
            pass  # a parallel request created it
    elif (read.last_read_message_id or 0) < message_id:
        read.last_read_message_id = message_id


async def list_messages(
    db: AsyncSession,
    user_id: int,
    kind: ChatKind,
    target_id: int,
    before: int | None = None,
) -> ChatHistory:
    chat, can_send = await _find_chat(db, user_id, kind, target_id)
    if chat is None:
        return ChatHistory(messages=[], has_more=False, can_send=can_send)

    query = (
        select(Message, User.username, User.profile_image)
        .outerjoin(User, User.id == Message.sender_id)
        .where(Message.chat_id == chat.id)
        .order_by(Message.id.desc())
        .limit(PAGE_SIZE + 1)
    )
    if before is not None:
        query = query.where(Message.id < before)
    rows = (await db.execute(query)).all()

    return ChatHistory(
        messages=[
            _read_message(message, username, profile_image)
            for message, username, profile_image in reversed(rows[:PAGE_SIZE])
        ],
        has_more=len(rows) > PAGE_SIZE,
        can_send=can_send,
    )


def _read_message(
    message: Message, username: str | None, profile_image: str | None
) -> ChatMessageRead:
    return ChatMessageRead(
        id=message.id,
        chat_id=message.chat_id,
        sender_id=message.sender_id,
        sender_username=username,
        sender_profile_image=profile_image,
        content=message.content,
        created_at=message.created_at,
    )


async def send_message(
    db: AsyncSession,
    sender: UserRetrievePublic,
    kind: ChatKind,
    target_id: int,
    content: str,
) -> tuple[ChatMessageRead, list[int]]:
    """Save a message and return it with the ids of everyone who should see it."""
    sender_id = sender.id
    chat, can_send = await _find_chat(db, sender_id, kind, target_id)
    if not can_send:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only message people who share a collection with you.",
        )

    if chat is None:
        chat = (
            Chat(collection_id=target_id)
            if kind == "collections"
            else Chat(direct_key=_direct_key(sender_id, target_id))
        )
        try:
            async with db.begin_nested():
                db.add(chat)
        except IntegrityError:  # both sides sent the first message at once
            chat, _ = await _find_chat(db, sender_id, kind, target_id)
            if chat is None:
                raise

    message = Message(chat_id=chat.id, sender_id=sender_id, content=content)
    db.add(message)
    await db.flush()
    # Never move backwards if a newer message was committed in the meantime.
    await db.execute(
        update(Chat)
        .where(
            Chat.id == chat.id,
            or_(Chat.last_message_id.is_(None), Chat.last_message_id < message.id),
        )
        .values(last_message_id=message.id)
    )
    await _advance_read(db, sender_id, chat.id, message.id)

    if kind == "collections":
        members = await db.scalars(
            select(UserCollection.user_id).where(
                UserCollection.collection_id == target_id
            )
        )
        recipient_ids = list(members.all())
    else:
        recipient_ids = [sender_id, target_id]

    result = _read_message(message, sender.username, sender.profile_image)
    await db.commit()
    return result, recipient_ids


async def mark_read(
    db: AsyncSession,
    user_id: int,
    kind: ChatKind,
    target_id: int,
    message_id: int,
) -> None:
    chat, _ = await _find_chat(db, user_id, kind, target_id)
    message = await db.get(Message, message_id)
    if chat is None or message is None or message.chat_id != chat.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Message not found."
        )
    await _advance_read(db, user_id, chat.id, message_id)
    await db.commit()


async def list_unread(db: AsyncSession, user_id: int) -> ChatUnread:
    own_collections = select(UserCollection.collection_id).where(
        UserCollection.user_id == user_id
    )
    contact_ids = (await db.scalars(_contact_ids(user_id).distinct())).all()
    direct_keys = {_direct_key(user_id, other): other for other in contact_ids}

    rows = await db.execute(
        select(Chat.collection_id, Chat.direct_key)
        .join(Message, Message.id == Chat.last_message_id)
        .outerjoin(
            UserChat, and_(UserChat.chat_id == Chat.id, UserChat.user_id == user_id)
        )
        .where(
            or_(
                UserChat.last_read_message_id.is_(None),
                UserChat.last_read_message_id < Chat.last_message_id,
            ),
            or_(Message.sender_id.is_(None), Message.sender_id != user_id),
            or_(
                Chat.collection_id.in_(own_collections),
                Chat.direct_key.in_(direct_keys),
            ),
        )
    )
    unread = ChatUnread(user_ids=[], collection_ids=[])
    for collection_id, direct_key in rows.all():
        if collection_id is not None:
            unread.collection_ids.append(collection_id)
        else:
            unread.user_ids.append(direct_keys[direct_key])
    return unread


async def anonymize_group_messages(
    db: AsyncSession,
    collection_id: int,
    user_id: int,
) -> None:
    """Keep a departed member's group messages without a sender. Does not commit."""
    group_chat = select(Chat.id).where(Chat.collection_id == collection_id)
    await db.execute(
        update(Message)
        .where(Message.chat_id.in_(group_chat), Message.sender_id == user_id)
        .values(sender_id=None)
    )


async def delete_user_chat_data(db: AsyncSession, user_id: int) -> None:
    """Remove a user's one-to-one chats and group messages. Does not commit."""
    # Their messages and read positions go with them through the database cascade.
    await db.execute(
        delete(Chat).where(
            or_(
                Chat.direct_key.startswith(f"{user_id}:"),
                Chat.direct_key.endswith(f":{user_id}"),
            )
        )
    )

    chat_ids = (
        await db.scalars(
            select(Message.chat_id).where(Message.sender_id == user_id).distinct()
        )
    ).all()
    await db.execute(delete(Message).where(Message.sender_id == user_id))
    newest_remaining = (
        select(func.max(Message.id)).where(Message.chat_id == Chat.id).scalar_subquery()
    )
    await db.execute(
        update(Chat)
        .where(Chat.id.in_(chat_ids))
        .values(last_message_id=newest_remaining)
    )


async def list_chat_contacts(
    db: AsyncSession,
    current_user_id: int,
) -> Sequence[User]:
    """Users sharing at least one collection with the current user.

    Admins get no exception here: chat is only between collection members.
    """
    own_collections = select(UserCollection.collection_id).where(
        UserCollection.user_id == current_user_id
    )
    contact_ids = select(UserCollection.user_id).where(
        UserCollection.collection_id.in_(own_collections)
    )
    result = await db.scalars(
        select(User)
        .where(User.id.in_(contact_ids), User.id != current_user_id)
        .order_by(func.lower(User.username), User.id)
    )
    return result.all()

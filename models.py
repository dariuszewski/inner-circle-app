from datetime import UTC, datetime, timedelta
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)


class Base(DeclarativeBase):
    pass


class MediaType(StrEnum):
    IMAGE = "image"
    VIDEO = "video"
    PDF = "pdf"


class ReactionType(StrEnum):
    LIKE = "like"
    LOVE = "love"
    HAHA = "haha"
    WOW = "wow"
    SAD = "sad"
    ANGRY = "angry"


class UserCollectionRole(StrEnum):
    CONTRIBUTOR = "contributor"
    MODERATOR = "moderator"


class UserRole(StrEnum):
    ADMIN = "admin"
    REGULAR = "regular"
    DEMO = "demo"


class VerificationTokenPurpose(StrEnum):
    USER_REGISTRATION = "user_registration"
    DEMO_USER_ELEVATION = "demo_user_elevation"
    EMAIL_CHANGE = "email_change"
    PASSWORD_RESET = "password_reset"
    ACCOUNT_DELETION = "account_deletion"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )

    username: Mapped[str] = mapped_column(
        String(30),
        unique=True,
        nullable=False,
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
    )
    hashed_password: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    is_verified: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
    )
    user_role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole,
            name="user_role",
            values_callable=lambda enum_class: [member.value for member in enum_class],
        ),
        nullable=False,
        default=UserRole.REGULAR,
    )

    profile_image: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    owned_collections: Mapped[list["Collection"]] = relationship(
        back_populates="created_by",
        passive_deletes=True,
    )

    collection_memberships: Mapped[list["UserCollection"]] = relationship(
        back_populates="user",
        passive_deletes=True,
    )

    uploaded_media: Mapped[list["Media"]] = relationship(
        back_populates="uploaded_by",
        passive_deletes=True,
    )
    comments: Mapped[list["Comment"]] = relationship(
        back_populates="author",
        passive_deletes=True,
    )
    reactions: Mapped[list["Reaction"]] = relationship(
        back_populates="user",
        passive_deletes=True,
    )
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user",
        passive_deletes=True,
    )
    verification_tokens: Mapped[list["VerificationToken"]] = relationship(
        back_populates="user",
        passive_deletes=True,
    )


class Collection(Base):
    __tablename__ = "collections"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )

    name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )

    description: Mapped[str | None] = mapped_column(
        String(300),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    cover_image_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "media.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_collections_cover_image_id",
        ),
        nullable=True,
    )

    created_by: Mapped["User | None"] = relationship(
        back_populates="owned_collections",
    )

    collection_memberships: Mapped[list["UserCollection"]] = relationship(
        back_populates="collection",
        passive_deletes=True,
    )

    media: Mapped[list["Media"]] = relationship(
        back_populates="collection",
        foreign_keys="Media.collection_id",
        passive_deletes=True,
    )

    cover_image: Mapped["Media | None"] = relationship(
        back_populates="cover_for_collections",
        foreign_keys=[cover_image_id],
    )

    invitations: Mapped[list["CollectionInvitation"]] = relationship(
        back_populates="collection",
        passive_deletes=True,
    )


class UserCollection(Base):
    __tablename__ = "user_collections"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    collection_id: Mapped[int] = mapped_column(
        ForeignKey("collections.id", ondelete="CASCADE"),
        primary_key=True,
    )

    user_role: Mapped[UserCollectionRole] = mapped_column(
        Enum(
            UserCollectionRole,
            name="user_collection_role",
            values_callable=lambda enum_class: [member.value for member in enum_class],
        ),
        nullable=False,
        default=UserCollectionRole.CONTRIBUTOR,
    )

    user: Mapped["User"] = relationship(
        back_populates="collection_memberships",
    )
    collection: Mapped["Collection"] = relationship(
        back_populates="collection_memberships",
    )


class CollectionInvitation(Base):
    __tablename__ = "collection_invitations"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )

    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        index=True,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    valid_until: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC) + timedelta(minutes=60),
    )

    collection_id: Mapped[int] = mapped_column(
        ForeignKey("collections.id", ondelete="CASCADE"),
        nullable=False,
    )

    collection: Mapped["Collection"] = relationship(
        back_populates="invitations",
    )


class Media(Base):
    __tablename__ = "media"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )

    file_path: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    file_size: Mapped[int | None] = mapped_column(
        nullable=True,
    )

    media_type: Mapped[MediaType] = mapped_column(
        Enum(
            MediaType,
            name="media_type",
            values_callable=lambda enum_class: [member.value for member in enum_class],
        ),
        nullable=False,
    )

    duration: Mapped[int | None] = mapped_column(
        nullable=True,
    )

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    uploaded_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    collection_id: Mapped[int] = mapped_column(
        ForeignKey("collections.id", ondelete="CASCADE"),
        nullable=False,
    )

    uploaded_by: Mapped["User"] = relationship(
        back_populates="uploaded_media",
    )

    collection: Mapped["Collection"] = relationship(
        back_populates="media",
        foreign_keys=[collection_id],
    )

    cover_for_collections: Mapped[list["Collection"]] = relationship(
        back_populates="cover_image",
        foreign_keys="Collection.cover_image_id",
    )

    comments: Mapped[list["Comment"]] = relationship(
        back_populates="media",
        passive_deletes=True,
    )

    reactions: Mapped[list["Reaction"]] = relationship(
        back_populates="media",
        passive_deletes=True,
    )


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )
    content: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    media_id: Mapped[int] = mapped_column(
        ForeignKey("media.id", ondelete="CASCADE"),
        nullable=False,
    )
    author_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    media: Mapped["Media"] = relationship(
        back_populates="comments",
    )
    author: Mapped["User | None"] = relationship(
        back_populates="comments",
    )


class Reaction(Base):
    __tablename__ = "reactions"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "media_id",
            name="uq_user_media_reaction",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )
    type: Mapped[ReactionType] = mapped_column(
        Enum(
            ReactionType,
            name="reaction_type",
            values_callable=lambda enum_class: [member.value for member in enum_class],
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    media_id: Mapped[int] = mapped_column(
        ForeignKey("media.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    media: Mapped["Media"] = relationship(
        back_populates="reactions",
    )
    user: Mapped["User"] = relationship(
        back_populates="reactions",
    )


class Chat(Base):
    """Either a one-to-one chat (direct_key) or a collection's group chat."""

    __tablename__ = "chats"

    __table_args__ = (
        CheckConstraint(
            "(collection_id IS NULL) != (direct_key IS NULL)",
            name="ck_chats_direct_or_collection",
        ),
    )

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )
    collection_id: Mapped[int | None] = mapped_column(
        ForeignKey("collections.id", ondelete="CASCADE"),
        unique=True,
        nullable=True,
    )
    # Both user ids, lowest first ("3:7"), so a pair can't get two chats.
    direct_key: Mapped[str | None] = mapped_column(
        String(50),
        unique=True,
        nullable=True,
    )
    last_message_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "messages.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_chats_last_message_id",
        ),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )


class UserChat(Base):
    """A user's read position. Group chat access comes from UserCollection."""

    __tablename__ = "user_chats"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    chat_id: Mapped[int] = mapped_column(
        ForeignKey("chats.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    # Unread when older than the chat's last_message_id, or NULL.
    # Not a foreign key: the position must survive deletion of that message.
    last_read_message_id: Mapped[int | None] = mapped_column(
        nullable=True,
    )


class Message(Base):
    __tablename__ = "messages"

    __table_args__ = (Index("ix_messages_chat_id_id", "chat_id", "id"),)

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )
    chat_id: Mapped[int] = mapped_column(
        ForeignKey("chats.id", ondelete="CASCADE"),
        nullable=False,
    )
    sender_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        # NULL once the sender has left the group chat's collection.
        nullable=True,
    )
    content: Mapped[str] = mapped_column(
        String(1000),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )
    family_id: Mapped[str] = mapped_column(
        String(64),
        index=True,
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        index=True,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )
    replaced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        default=None,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    user: Mapped["User"] = relationship(
        back_populates="refresh_tokens",
    )


class VerificationToken(Base):
    __tablename__ = "verification_tokens"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )

    token_hash: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        index=True,
        nullable=False,
    )

    purpose: Mapped[VerificationTokenPurpose] = mapped_column(
        Enum(
            VerificationTokenPurpose,
            name="verification_token_purpose",
            values_callable=lambda enum_class: [member.value for member in enum_class],
        ),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    is_used: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
    )

    current_email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    future_email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    future_password_hash: Mapped[str | None] = mapped_column(
        String(256),
        nullable=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    user: Mapped["User"] = relationship(
        back_populates="verification_tokens",
    )

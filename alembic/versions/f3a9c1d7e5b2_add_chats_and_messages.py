"""add chats, user chats and messages

Revision ID: f3a9c1d7e5b2
Revises: 47a2ad67f80e
Create Date: 2027-01-02 11:55:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f3a9c1d7e5b2"
down_revision: str | Sequence[str] | None = "47a2ad67f80e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "chats",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("collection_id", sa.Integer(), nullable=True),
        sa.Column("direct_key", sa.String(length=50), nullable=True),
        sa.Column("last_message_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(collection_id IS NULL) != (direct_key IS NULL)",
            name="ck_chats_direct_or_collection",
        ),
        sa.ForeignKeyConstraint(
            ["collection_id"], ["collections.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_id"),
        sa.UniqueConstraint("direct_key"),
    )
    op.create_table(
        "messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("chat_id", sa.Integer(), nullable=False),
        sa.Column("sender_id", sa.Integer(), nullable=True),
        sa.Column("content", sa.String(length=1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["chat_id"], ["chats.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_messages_chat_id_id", "messages", ["chat_id", "id"])
    # Added afterwards because chats and messages reference each other.
    op.create_foreign_key(
        "fk_chats_last_message_id",
        "chats",
        "messages",
        ["last_message_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_table(
        "user_chats",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("chat_id", sa.Integer(), nullable=False),
        sa.Column("last_read_message_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["chat_id"], ["chats.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "chat_id"),
    )
    op.create_index("ix_user_chats_chat_id", "user_chats", ["chat_id"])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("user_chats")
    op.drop_constraint("fk_chats_last_message_id", "chats", type_="foreignkey")
    op.drop_table("messages")
    op.drop_table("chats")

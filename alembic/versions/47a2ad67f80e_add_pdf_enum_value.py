"""add pdf enum value

Revision ID: 47a2ad67f80e
Revises: c6db04eeed01
Create Date: 2026-12-13 20:31:14.290260

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "47a2ad67f80e"
down_revision: str | Sequence[str] | None = "c6db04eeed01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("ALTER TYPE media_type ADD VALUE IF NOT EXISTS 'pdf'")


def downgrade() -> None:
    """Downgrade schema."""
    # PostgreSQL cannot remove an enum value directly without recreating the type.
    pass

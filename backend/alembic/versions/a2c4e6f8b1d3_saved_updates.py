"""saved updates

Revision ID: a2c4e6f8b1d3
Revises: e1b8c4d7a2f9
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a2c4e6f8b1d3"
down_revision: Union[str, None] = "e1b8c4d7a2f9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "saved_updates",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("update_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["update_id"], ["daily_updates.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "update_id", name="uq_saved_update"),
    )
    op.create_index("ix_saved_updates_user_id", "saved_updates", ["user_id"], unique=False)
    op.create_index("ix_saved_updates_update_id", "saved_updates", ["update_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_saved_updates_update_id", table_name="saved_updates")
    op.drop_index("ix_saved_updates_user_id", table_name="saved_updates")
    op.drop_table("saved_updates")

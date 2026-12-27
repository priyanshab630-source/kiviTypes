"""storybook reels

Revision ID: 4c8f2a1b7d90
Revises: 9d17631b1f7e
Create Date: 2026-12-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "4c8f2a1b7d90"
down_revision: Union[str, None] = "9d17631b1f7e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("memory_videos", sa.Column("reel_style", sa.String(length=20), server_default="photo", nullable=False))
    op.add_column("memory_videos", sa.Column("render_attempts", sa.Integer(), server_default="0", nullable=False))
    op.create_table(
        "memory_scenes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("memory_video_id", sa.String(length=36), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("visual_description", sa.Text(), nullable=False),
        sa.Column("caption", sa.String(length=280), nullable=True),
        sa.Column("duration_seconds", sa.Float(), nullable=False),
        sa.Column("image_asset_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["memory_video_id"], ["memory_videos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["image_asset_id"], ["media_assets.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_memory_scenes_memory_video_id", "memory_scenes", ["memory_video_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_memory_scenes_memory_video_id", table_name="memory_scenes")
    op.drop_table("memory_scenes")
    op.drop_column("memory_videos", "render_attempts")
    op.drop_column("memory_videos", "reel_style")

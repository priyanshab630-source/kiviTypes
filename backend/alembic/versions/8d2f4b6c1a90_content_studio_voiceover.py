"""content studio voiceover and dubbing

Revision ID: 8d2f4b6c1a90
Revises: 4c8f2a1b7d90
Create Date: 2026-12-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "8d2f4b6c1a90"
down_revision: Union[str, None] = "4c8f2a1b7d90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("memory_videos", sa.Column("voiceover_enabled", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("memory_videos", sa.Column("narration_storage_key", sa.String(length=600), nullable=True))
    op.add_column("memory_videos", sa.Column("narration_language", sa.String(length=20), nullable=True))
    op.create_table(
        "dubbing_jobs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("memory_video_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("provider_job_id", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("target_languages", sa.JSON(), nullable=False),
        sa.Column("exports", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["memory_video_id"], ["memory_videos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dubbing_jobs_memory_video_id", "dubbing_jobs", ["memory_video_id"], unique=False)
    op.create_index("ix_dubbing_jobs_user_id", "dubbing_jobs", ["user_id"], unique=False)
    op.create_index("ix_dubbing_jobs_provider_job_id", "dubbing_jobs", ["provider_job_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_dubbing_jobs_provider_job_id", table_name="dubbing_jobs")
    op.drop_index("ix_dubbing_jobs_user_id", table_name="dubbing_jobs")
    op.drop_index("ix_dubbing_jobs_memory_video_id", table_name="dubbing_jobs")
    op.drop_table("dubbing_jobs")
    op.drop_column("memory_videos", "narration_language")
    op.drop_column("memory_videos", "narration_storage_key")
    op.drop_column("memory_videos", "voiceover_enabled")

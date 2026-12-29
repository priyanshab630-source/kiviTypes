"""invitation join code

Revision ID: c3a7e5d2b1f0
Revises: 8d2f4b6c1a90
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c3a7e5d2b1f0"
down_revision: Union[str, None] = "8d2f4b6c1a90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("family_invitations", sa.Column("join_code", sa.String(length=16), nullable=True))
    op.create_index("ix_family_invitations_join_code", "family_invitations", ["join_code"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_family_invitations_join_code", table_name="family_invitations")
    op.drop_column("family_invitations", "join_code")

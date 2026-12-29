"""backfill invitation join codes

Revision ID: e1b8c4d7a2f9
Revises: c3a7e5d2b1f0
Create Date: 2026-12-29
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import secrets

revision: str = "e1b8c4d7a2f9"
down_revision: Union[str, None] = "c3a7e5d2b1f0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(8))


def upgrade() -> None:
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id FROM family_invitations WHERE join_code IS NULL")).fetchall()
    if not rows:
        return
    existing = {row[0] for row in conn.execute(sa.text("SELECT join_code FROM family_invitations WHERE join_code IS NOT NULL")).fetchall()}
    for (invitation_id,) in rows:
        code = _new_code()
        while code in existing:
            code = _new_code()
        existing.add(code)
        conn.execute(
            sa.text("UPDATE family_invitations SET join_code = :code WHERE id = :id"),
            {"code": code, "id": invitation_id},
        )


def downgrade() -> None:
    pass

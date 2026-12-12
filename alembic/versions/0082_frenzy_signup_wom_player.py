"""frenzy signup wom player id

Revision ID: 0082
Revises: 0081
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0082"
down_revision = "0081"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "frenzy_signups", sa.Column("wom_player_id", sa.BigInteger(), nullable=True)
    )
    op.create_index(
        "ix_frenzy_signups_wom_player_id", "frenzy_signups", ["wom_player_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_frenzy_signups_wom_player_id", table_name="frenzy_signups")
    op.drop_column("frenzy_signups", "wom_player_id")

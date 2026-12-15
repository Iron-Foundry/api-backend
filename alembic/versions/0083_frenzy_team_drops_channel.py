"""frenzy team drops channel

Revision ID: 0083
Revises: 0082
Create Date: 2026-12-15
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0083"
down_revision = "0082"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "frenzy_discord_teams",
        sa.Column("drops_channel_id", sa.BigInteger(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("frenzy_discord_teams", "drops_channel_id")

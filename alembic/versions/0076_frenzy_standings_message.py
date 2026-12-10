"""frenzy standings message

Revision ID: 0076
Revises: 0075
Create Date: 2026-12-10
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0076"
down_revision = "0075"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "frenzy_discord_events",
        sa.Column("standings_message_id", sa.BigInteger(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("frenzy_discord_events", "standings_message_id")

"""frenzy discord channels

Revision ID: 0075
Revises: 0074
Create Date: 2026-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0075"
down_revision = "0074"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("frenzy_events", sa.Column("rules", sa.Text(), nullable=True))
    op.create_table(
        "frenzy_discord_events",
        sa.Column(
            "event_id",
            sa.BigInteger(),
            sa.ForeignKey("frenzy_events.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("category_id", sa.BigInteger(), nullable=True),
        sa.Column("rules_channel_id", sa.BigInteger(), nullable=True),
        sa.Column("standings_channel_id", sa.BigInteger(), nullable=True),
        sa.Column("announcements_channel_id", sa.BigInteger(), nullable=True),
        sa.Column("rules_message_id", sa.BigInteger(), nullable=True),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False),
    )
    op.create_table(
        "frenzy_discord_teams",
        sa.Column(
            "team_id",
            sa.BigInteger(),
            sa.ForeignKey("frenzy_teams.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("role_id", sa.BigInteger(), nullable=True),
        sa.Column("category_id", sa.BigInteger(), nullable=True),
        sa.Column("general_channel_id", sa.BigInteger(), nullable=True),
        sa.Column("planning_channel_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "voice_channel_ids",
            postgresql.JSONB(),
            nullable=False,
            server_default="[]",
        ),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("frenzy_discord_teams")
    op.drop_table("frenzy_discord_events")
    op.drop_column("frenzy_events", "rules")

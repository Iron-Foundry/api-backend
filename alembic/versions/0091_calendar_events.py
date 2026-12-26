"""calendar events

Revision ID: 0091
Revises: 0090
Create Date: 2026-12-26
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

from alembic import op

revision = "0091"
down_revision = "0090"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "discord_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("starts_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("ends_at", sa.TIMESTAMP(timezone=True)),
        sa.Column("location", sa.Text()),
        sa.Column("channel_id", sa.BigInteger()),
        sa.Column("channel_name", sa.Text()),
        sa.Column("host_name", sa.Text()),
        sa.Column("site_host_name", sa.Text()),
        sa.Column("interested", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("interested_names", pg.JSONB(), nullable=False, server_default="[]"),
        sa.Column("image_url", sa.Text()),
        sa.Column("url", sa.Text(), nullable=False),
    )
    op.create_index("ix_discord_events_starts_at", "discord_events", ["starts_at"])
    op.create_table(
        "calendar_banners",
        sa.Column("kind", sa.Text(), primary_key=True),
        sa.Column("event_id", sa.BigInteger(), primary_key=True, autoincrement=False),
        sa.Column(
            "asset_id",
            pg.UUID(as_uuid=True),
            sa.ForeignKey("assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("discord_image_url", sa.Text()),
    )


def downgrade() -> None:
    op.drop_table("calendar_banners")
    op.drop_index("ix_discord_events_starts_at", table_name="discord_events")
    op.drop_table("discord_events")

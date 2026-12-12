"""frenzy team priorities and source flags

Revision ID: 0079
Revises: 0078
Create Date: 2026-12-12
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0079"
down_revision = "0078"
branch_labels = None
depends_on = None


def _team_id() -> sa.Column[int]:
    return sa.Column(
        "team_id",
        sa.BigInteger(),
        sa.ForeignKey("frenzy_teams.id", ondelete="CASCADE"),
        primary_key=True,
    )


def upgrade() -> None:
    op.create_table(
        "frenzy_team_priorities",
        _team_id(),
        sa.Column("position", sa.Integer(), primary_key=True),
        sa.Column("tier", sa.Text(), nullable=False),
        sa.Column("source_name", sa.Text(), nullable=False),
        sa.Column("item_name", sa.Text(), nullable=True),
        sa.Column("updated_by", sa.BigInteger(), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False),
    )
    op.create_table(
        "frenzy_source_flags",
        _team_id(),
        sa.Column("discord_user_id", sa.BigInteger(), primary_key=True),
        sa.Column("tier", sa.Text(), primary_key=True),
        sa.Column("source_name", sa.Text(), primary_key=True),
        sa.Column("flagged_at", sa.TIMESTAMP(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("frenzy_source_flags")
    op.drop_table("frenzy_team_priorities")

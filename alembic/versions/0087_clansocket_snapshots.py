"""clansocket snapshots

Revision ID: 0087
Revises: 0086
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0087"
down_revision = "0086"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "clansocket_snapshots",
        sa.Column("account_hash", sa.Text(), primary_key=True),
        sa.Column("kind", sa.Text(), primary_key=True),
        sa.Column("data", JSONB(), nullable=False),
        sa.Column("received_at", sa.TIMESTAMP(timezone=True), nullable=False),
    )
    op.create_table(
        "combat_achievement_tasks",
        sa.Column("task_id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("tier", sa.Text(), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False),
        sa.Column("boss_name", sa.Text(), nullable=False),
    )
    op.create_index(
        "ix_combat_achievement_tasks_tier", "combat_achievement_tasks", ["tier"]
    )
    op.execute(
        "CREATE INDEX ix_events_type_player_lower ON events (type, lower(player_name))"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_events_type_player_lower")
    op.drop_index(
        "ix_combat_achievement_tasks_tier", table_name="combat_achievement_tasks"
    )
    op.drop_table("combat_achievement_tasks")
    op.drop_table("clansocket_snapshots")

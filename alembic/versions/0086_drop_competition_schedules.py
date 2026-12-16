"""drop competition schedules and ballot tokens

Revision ID: 0086
Revises: 0085
Create Date: 2026-12-16
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0086"
down_revision = "0085"
branch_labels = None
depends_on = None

_SCHEDULES = """
    CREATE TABLE competition_schedules (
        id BIGSERIAL PRIMARY KEY,
        name TEXT NOT NULL,
        description TEXT,
        is_active BOOLEAN NOT NULL DEFAULT TRUE,
        poll_channel_id BIGINT NOT NULL,
        results_channel_id BIGINT NOT NULL,
        poll_duration_hours FLOAT NOT NULL,
        competition_duration_hours FLOAT NOT NULL,
        recurrence_days FLOAT NOT NULL,
        poll_options JSONB NOT NULL DEFAULT '[]',
        title_template TEXT NOT NULL DEFAULT '{metric} Competition',
        next_poll_at TIMESTAMPTZ,
        created_by BIGINT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        poll_version INTEGER NOT NULL DEFAULT 1,
        token_config_override JSONB
    )
"""

_RUNS = """
    CREATE TABLE scheduled_competition_runs (
        id BIGSERIAL PRIMARY KEY,
        schedule_id BIGINT NOT NULL REFERENCES competition_schedules(id) ON DELETE CASCADE,
        status TEXT NOT NULL DEFAULT 'pending_poll',
        poll_options_override JSONB,
        discord_poll_message_id BIGINT,
        discord_poll_channel_id BIGINT,
        winning_metric TEXT,
        wom_competition_id INTEGER,
        competition_title TEXT,
        poll_starts_at TIMESTAMPTZ,
        poll_ends_at TIMESTAMPTZ,
        competition_starts_at TIMESTAMPTZ,
        competition_ends_at TIMESTAMPTZ,
        error_detail TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        tokens_awarded_at TIMESTAMPTZ,
        votes_refunded_at TIMESTAMPTZ
    )
"""


def upgrade() -> None:
    op.drop_table("ballot_poll_votes")
    op.drop_table("ballot_token_transactions")
    op.drop_table("ballot_token_accounts")
    op.drop_table("scheduled_competition_runs")
    op.drop_table("competition_schedules")


def _ballot_tables() -> None:
    op.create_table(
        "ballot_token_accounts",
        sa.Column("discord_user_id", sa.BigInteger(), primary_key=True),
        sa.Column("balance", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["discord_user_id"], ["users.discord_user_id"], ondelete="CASCADE"
        ),
    )
    op.create_table(
        "ballot_token_transactions",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("discord_user_id", sa.BigInteger(), nullable=False),
        sa.Column("delta", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("run_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id"], ["scheduled_competition_runs.id"], ondelete="SET NULL"
        ),
    )
    op.create_index(
        "ix_ballot_token_transactions_user",
        "ballot_token_transactions",
        ["discord_user_id"],
    )
    op.create_table(
        "ballot_poll_votes",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("discord_user_id", sa.BigInteger(), nullable=False),
        sa.Column("metric", sa.Text(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id"], ["scheduled_competition_runs.id"], ondelete="CASCADE"
        ),
        sa.UniqueConstraint("run_id", "discord_user_id", name="uq_ballot_vote_once"),
    )
    op.create_index("ix_ballot_poll_votes_run", "ballot_poll_votes", ["run_id"])


def downgrade() -> None:
    op.execute(_SCHEDULES)
    op.execute(_RUNS)
    op.execute(
        "CREATE INDEX ix_scheduled_competition_runs_schedule_status "
        "ON scheduled_competition_runs(schedule_id, status)"
    )
    _ballot_tables()

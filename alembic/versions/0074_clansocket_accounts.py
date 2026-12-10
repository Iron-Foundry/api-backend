"""clansocket accounts

Revision ID: 0074
Revises: 0073
Create Date: 2026-12-10
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0074"
down_revision = "0073"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "clansocket_accounts",
        sa.Column("account_hash", sa.Text(), primary_key=True),
        sa.Column("rsn", sa.Text(), nullable=False),
        sa.Column("seen_at", sa.TIMESTAMP(timezone=True), nullable=False),
    )
    op.create_table(
        "clansocket_deliveries",
        sa.Column("delivery_id", sa.Text(), primary_key=True),
        sa.Column("received_at", sa.TIMESTAMP(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_clansocket_deliveries_received_at",
        "clansocket_deliveries",
        ["received_at"],
    )
    op.create_index(
        "ix_frenzy_signups_lower_rsn",
        "frenzy_signups",
        [sa.text("lower(rsn)")],
    )


def downgrade() -> None:
    op.drop_index("ix_frenzy_signups_lower_rsn", table_name="frenzy_signups")
    op.drop_index(
        "ix_clansocket_deliveries_received_at", table_name="clansocket_deliveries"
    )
    op.drop_table("clansocket_deliveries")
    op.drop_table("clansocket_accounts")

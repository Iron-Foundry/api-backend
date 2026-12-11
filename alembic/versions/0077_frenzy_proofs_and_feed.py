"""frenzy proofs and feed, and the ClanSocket account lookup by RSN

Revision ID: 0077
Revises: 0076
Create Date: 2026-12-11
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0077"
down_revision = "0076"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "frenzy_submissions",
        sa.Column(
            "proof_urls",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.add_column(
        "frenzy_events", sa.Column("feed_webhook_url", sa.Text(), nullable=True)
    )
    op.create_index(
        "ix_clansocket_accounts_rsn_lower",
        "clansocket_accounts",
        [sa.text("lower(rsn)")],
    )


def downgrade() -> None:
    op.drop_index("ix_clansocket_accounts_rsn_lower", table_name="clansocket_accounts")
    op.drop_column("frenzy_events", "feed_webhook_url")
    op.drop_column("frenzy_submissions", "proof_urls")

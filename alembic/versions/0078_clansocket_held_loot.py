"""clansocket held loot

Revision ID: 0078
Revises: 0077
Create Date: 2026-12-11
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0078"
down_revision = "0077"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "clansocket_held_loot",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_hash", sa.Text(), nullable=False),
        sa.Column("frame_id", sa.Text(), nullable=True),
        sa.Column("loot", postgresql.JSONB(), nullable=False),
        sa.Column("received_at", sa.TIMESTAMP(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_clansocket_held_loot_account_hash",
        "clansocket_held_loot",
        ["account_hash"],
    )
    op.create_index(
        "ix_clansocket_held_loot_received_at",
        "clansocket_held_loot",
        ["received_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_clansocket_held_loot_received_at", table_name="clansocket_held_loot"
    )
    op.drop_index(
        "ix_clansocket_held_loot_account_hash", table_name="clansocket_held_loot"
    )
    op.drop_table("clansocket_held_loot")

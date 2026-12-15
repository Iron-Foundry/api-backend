"""frenzy announced progress

Revision ID: 0084
Revises: 0083
Create Date: 2026-12-15
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0084"
down_revision = "0083"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Existing events stay null, so their first pass stores marks and sends no line.
    op.add_column(
        "frenzy_events", sa.Column("announced_progress", JSONB(), nullable=True)
    )
    op.alter_column(
        "frenzy_events", "announced_progress", server_default=sa.text("'{}'::jsonb")
    )


def downgrade() -> None:
    op.drop_column("frenzy_events", "announced_progress")

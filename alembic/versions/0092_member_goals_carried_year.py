"""member goals carried year

Revision ID: 0092
Revises: 0091
Create Date: 2026-12-26
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0092"
down_revision = "0091"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A fixed year, so a deploy after New Year still carries the goals of 2026.
    op.add_column(
        "member_goals",
        sa.Column("carried_year", sa.Integer(), nullable=False, server_default="2026"),
    )


def downgrade() -> None:
    op.drop_column("member_goals", "carried_year")

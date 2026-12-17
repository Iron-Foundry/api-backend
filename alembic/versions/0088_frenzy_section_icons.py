"""frenzy section icons

Revision ID: 0088
Revises: 0087
Create Date: 2026-12-17
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0088"
down_revision = "0087"
branch_labels = None
depends_on = None

_TABLES = ("frenzy_templates", "frenzy_template_versions")


def upgrade() -> None:
    for table in _TABLES:
        op.add_column(
            table,
            sa.Column(
                "section_icons",
                JSONB(),
                nullable=False,
                server_default=sa.text("'{}'::jsonb"),
            ),
        )


def downgrade() -> None:
    for table in _TABLES:
        op.drop_column(table, "section_icons")

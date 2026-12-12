"""frenzy tier points and points per ehb

Revision ID: 0080
Revises: 0079
Create Date: 2026-12-12
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0080"
down_revision = "0079"
branch_labels = None
depends_on = None

TIERS = ("tier1", "tier2", "tier3", "tier4")
TABLES = ("frenzy_templates", "frenzy_template_versions")

Entry = dict[str, Any]


def _to_tier_points(entry: Entry) -> Entry:
    step = entry.get("point_step", 0)
    kept = {k: v for k, v in entry.items() if k != "point_step"}
    return {**kept, **{f"{t}_points": step for t in TIERS}}


def _to_point_step(entry: Entry) -> Entry:
    kept = {k: v for k, v in entry.items() if k not in {f"{t}_points" for t in TIERS}}
    return {**kept, "point_step": entry.get("tier1_points", 0)}


def _entries_table(name: str) -> sa.TableClause:
    return sa.table(
        name,
        sa.column("id", sa.BigInteger),
        sa.column("activities", postgresql.JSONB),
        sa.column("milestones", postgresql.JSONB),
    )


def _rewrite(change: Callable[[Entry], Entry]) -> None:
    bind = op.get_bind()
    for name in TABLES:
        table = _entries_table(name)
        rows = bind.execute(
            sa.select(table.c.id, table.c.activities, table.c.milestones)
        )
        for row_id, activities, milestones in rows.all():
            bind.execute(
                sa.update(table)
                .where(table.c.id == row_id)
                .values(
                    activities=[change(e) for e in activities or []],
                    milestones={
                        k: [change(e) for e in v] for k, v in (milestones or {}).items()
                    },
                )
            )


def upgrade() -> None:
    op.add_column(
        "frenzy_templates", sa.Column("points_per_ehb", sa.Float(), nullable=True)
    )
    _rewrite(_to_tier_points)


def downgrade() -> None:
    _rewrite(_to_point_step)
    op.drop_column("frenzy_templates", "points_per_ehb")

"""one ranking per name

Keeps the newest row of each name in both ranking tables, and makes the names
unique whatever their case. The ranking run writes both tables again each hour,
so the downgrade does not bring the older rows back.

Revision ID: 0090
Revises: 0089
Create Date: 2026-12-23
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "0090"
down_revision = "0089"
branch_labels = None
depends_on = None

TABLES = {"player_rankings": "updated_at", "player_snapshots": "fetched_at"}


def older_rows_statement(table: str, written_at: str) -> sa.Delete:
    rows = sa.table(table, sa.column("id"), sa.column("rsn"), sa.column(written_at))
    place = sa.func.row_number().over(
        partition_by=sa.func.lower(rows.c.rsn),
        order_by=[rows.c[written_at].desc(), rows.c.id.desc()],
    )
    placed = sa.select(rows.c.id, place.label("place")).subquery()
    return sa.delete(rows).where(
        rows.c.id.in_(sa.select(placed.c.id).where(placed.c.place > 1))
    )


def upgrade() -> None:
    for table, written_at in TABLES.items():
        op.execute(older_rows_statement(table, written_at))
        op.drop_constraint(f"uq_{table}_rsn", table, type_="unique")
        op.create_index(
            f"uq_{table}_rsn_lower", table, [sa.text("lower(rsn)")], unique=True
        )


def downgrade() -> None:
    for table in TABLES:
        op.drop_index(f"uq_{table}_rsn_lower", table_name=table)
        op.create_unique_constraint(f"uq_{table}_rsn", table, ["rsn"])

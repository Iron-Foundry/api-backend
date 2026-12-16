"""Compare the planned metric rows with the stored ones, and write them."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import WomMetricName

from .matching import WomMetricNameRow


async def stored_rows(session: AsyncSession) -> dict[str, WomMetricNameRow]:
    rows = await session.scalars(select(WomMetricName))
    return {
        r.metric: WomMetricNameRow(r.metric, r.kind, r.display_name, tuple(r.aliases))
        for r in rows
    }


def row_changes(
    stored: dict[str, WomMetricNameRow], planned: list[WomMetricNameRow]
) -> list[str]:
    """One line for each metric the write adds, changes or removes."""
    lines: list[str] = []
    planned_by_metric = {row.metric: row for row in planned}
    for row in planned:
        old = stored.get(row.metric)
        if old is None:
            lines.append(
                f"add {row.metric}: {row.display_name}, {len(row.aliases)} aliases"
            )
        elif old != row:
            added = sorted(set(row.aliases) - set(old.aliases))
            removed = sorted(set(old.aliases) - set(row.aliases))
            lines.append(
                f"change {row.metric}: +{added} -{removed} name {row.display_name}"
            )
    lines += [f"remove {m}" for m in sorted(set(stored) - set(planned_by_metric))]
    return lines


async def write_rows(
    session: AsyncSession, planned: list[WomMetricNameRow], now: datetime
) -> None:
    """Upsert every planned row and delete the metrics WOM no longer has. Does not commit."""
    values = [
        {
            "metric": row.metric,
            "kind": row.kind,
            "display_name": row.display_name,
            "aliases": list(row.aliases),
            "updated_at": now,
        }
        for row in planned
    ]
    upsert = insert(WomMetricName).values(values)
    await session.execute(
        upsert.on_conflict_do_update(
            index_elements=[WomMetricName.metric],
            set_={
                "kind": upsert.excluded.kind,
                "display_name": upsert.excluded.display_name,
                "aliases": upsert.excluded.aliases,
                "updated_at": upsert.excluded.updated_at,
            },
        )
    )
    await session.execute(
        delete(WomMetricName).where(
            WomMetricName.metric.not_in([r.metric for r in planned])
        )
    )

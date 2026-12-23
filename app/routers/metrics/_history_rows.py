"""The raw and compacted metric rows of one service and module, as history records."""

from __future__ import annotations

from datetime import datetime
from typing import Any, NamedTuple

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import MetricRecordCompact
from app.services.clan_chat_metrics import MODULE_NAME as CLAN_CHAT_MODULE

# Each row of these modules counts the events since the row before it, so a
# skipped row or an average loses events.
_COUNTED_MODULES = {CLAN_CHAT_MODULE}

_SUM_KEYS = {
    "total_requests",
    "total_calls",
    "total_errors_4xx",
    "total_errors_5xx",
    "errors_4xx",
    "errors_5xx",
    "total_req_bytes",
    "total_resp_bytes",
    "messages_dispatched",
    "closed_today",
}

_SAMPLED_ROWS = text("""
    SELECT DISTINCT ON (
        FLOOR(EXTRACT(epoch FROM (recorded_at - :from_ts)) / :interval_secs)
    )
    recorded_at, metrics
    FROM metric_records
    WHERE service_name  = :svc
      AND module_name   = :mod
      AND recorded_at  >= :from_ts
      AND recorded_at  <= :to_ts
    ORDER BY
        FLOOR(EXTRACT(epoch FROM (recorded_at - :from_ts)) / :interval_secs),
        recorded_at ASC
""")

_SUMMED_ROWS = text("""
    SELECT MIN(first_at) AS recorded_at, jsonb_object_agg(key, total) AS metrics
    FROM (
        SELECT
            FLOOR(
                EXTRACT(epoch FROM (recorded_at - :from_ts)) / :interval_secs
            ) AS bucket,
            entry.key AS key,
            MIN(recorded_at) AS first_at,
            SUM(CAST(entry.value AS numeric)) AS total
        FROM metric_records, jsonb_each_text(metrics) AS entry
        WHERE service_name  = :svc
          AND module_name   = :mod
          AND recorded_at  >= :from_ts
          AND recorded_at  <= :to_ts
        GROUP BY 1, 2
    ) AS counts
    GROUP BY bucket
    ORDER BY bucket
""")


class HistoryAsk(NamedTuple):
    service: str
    module: str
    start: datetime
    end: datetime
    max_points: int


def _flatten_compact_metrics(
    metrics_agg: dict[str, Any], *, counted: bool
) -> dict[str, Any]:
    """Flatten compact {min,max,avg,sum,count} metrics to scalar values for frontend compatibility."""
    result = {}
    for key, val in metrics_agg.items():
        if isinstance(val, dict) and "avg" in val:
            result[key] = val["sum"] if counted or key in _SUM_KEYS else val["avg"]
        else:
            result[key] = val
    return result


async def raw_records(session: AsyncSession, ask: HistoryAsk) -> list[dict[str, Any]]:
    """One record per time bucket: its summed counts, or its first row."""
    query = _SUMMED_ROWS if ask.module in _COUNTED_MODULES else _SAMPLED_ROWS
    seconds = (ask.end - ask.start).total_seconds()
    rows = await session.execute(
        query,
        {
            "svc": ask.service,
            "mod": ask.module,
            "from_ts": ask.start,
            "to_ts": ask.end,
            "interval_secs": max(1, int(seconds / ask.max_points)),
        },
    )
    return [
        {
            "recorded_at": r["recorded_at"].isoformat(),
            "metrics": r["metrics"],
            "is_compact": False,
        }
        for r in rows.mappings()
    ]


async def compact_records(
    session: AsyncSession, ask: HistoryAsk
) -> list[dict[str, Any]]:
    """One record per compacted day."""
    rows = await session.execute(
        select(MetricRecordCompact)
        .where(
            MetricRecordCompact.service_name == ask.service,
            MetricRecordCompact.module_name == ask.module,
            MetricRecordCompact.date >= ask.start.date(),
            MetricRecordCompact.date <= ask.end.date(),
        )
        .order_by(MetricRecordCompact.date.desc())
    )
    counted = ask.module in _COUNTED_MODULES
    return [
        {
            "recorded_at": r.date.isoformat(),
            "metrics": _flatten_compact_metrics(r.metrics_agg, counted=counted),
            "sample_count": r.sample_count,
            "is_compact": True,
        }
        for r in rows.scalars()
    ]

"""The bandwidth totals and the Wise Old Man rate limit history."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import MetricRecord
from app.dependencies import get_current_user, get_session

from ._helpers import require_staff

router = APIRouter()


@router.get("/metrics/bandwidth")
async def metrics_bandwidth(
    service: str = Query(default="api-backend"),
    module: str = Query(default="endpoints"),
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Return all-time total request and response bytes for a service/module pair."""
    await require_staff(current_user, session)

    raw = await session.execute(
        text(
            """
            SELECT
                COALESCE(SUM((metrics->>'total_req_bytes')::bigint), 0),
                COALESCE(SUM((metrics->>'total_resp_bytes')::bigint), 0)
            FROM metric_records
            WHERE service_name = :svc AND module_name = :mod
              AND metrics ? 'total_req_bytes'
            """
        ),
        {"svc": service, "mod": module},
    )
    raw_req, raw_resp = raw.one()

    compact = await session.execute(
        text(
            """
            SELECT
                COALESCE(SUM((metrics_agg->'total_req_bytes'->>'sum')::bigint), 0),
                COALESCE(SUM((metrics_agg->'total_resp_bytes'->>'sum')::bigint), 0)
            FROM metric_records_compact
            WHERE service_name = :svc AND module_name = :mod
              AND metrics_agg ? 'total_req_bytes'
            """
        ),
        {"svc": service, "mod": module},
    )
    compact_req, compact_resp = compact.one()

    return {
        "total_req_bytes": int(raw_req) + int(compact_req),
        "total_resp_bytes": int(raw_resp) + int(compact_resp),
    }


@router.get("/metrics/wom-rate-limit")
async def wom_rate_limit_metrics(
    minutes: int = Query(default=60, ge=5, le=1440),
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, Any]]:
    """Return WOM rate-limit snapshots from DB (last N minutes) merged with in-memory."""
    await require_staff(current_user, session)
    from app.services.http.wom_queue import get_wom_queue

    cutoff = datetime.now(UTC) - timedelta(minutes=minutes)
    db_rows = (
        (
            await session.execute(
                select(MetricRecord)
                .where(
                    MetricRecord.service_name == "api-backend",
                    MetricRecord.module_name == "wom_rate_limit",
                    MetricRecord.recorded_at >= cutoff,
                )
                .order_by(MetricRecord.recorded_at)
            )
        )
        .scalars()
        .all()
    )

    seen_ts: set[float] = set()
    result: list[dict[str, Any]] = []

    for row in db_rows:
        ts = row.recorded_at.timestamp()
        seen_ts.add(round(ts, 1))
        result.append(
            {
                "ts": ts,
                "remaining": row.metrics.get("remaining", 100),
                "reservedUsed": row.metrics.get("reserved_used", 0),
                "queueHigh": row.metrics.get("queue_high", 0),
                "queueNormal": row.metrics.get("queue_normal", 0),
                "queueLow": row.metrics.get("queue_low", 0),
            }
        )

    result.extend(
        {
            "ts": s.ts,
            "remaining": s.remaining,
            "reservedUsed": s.reserved_used,
            "queueHigh": s.queue_high,
            "queueNormal": s.queue_normal,
            "queueLow": s.queue_low,
        }
        for s in get_wom_queue().snapshot_history()
        if round(s.ts, 1) not in seen_ts
    )

    result.sort(key=lambda r: r["ts"])
    return result

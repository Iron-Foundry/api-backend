from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_user, get_session

from ._helpers import require_staff
from ._history_rows import HistoryAsk, compact_records, raw_records

router = APIRouter()


@router.get("/metrics/history")
async def metrics_history(
    service: str = Query(...),
    module: str = Query(...),
    from_: datetime = Query(
        alias="from",
        default_factory=lambda: datetime.now(UTC) - timedelta(days=7),
    ),
    to: datetime = Query(default_factory=lambda: datetime.now(UTC)),
    max_points: int = Query(default=300, ge=10, le=500),
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Return merged raw + compact metric history for a service/module pair.

    The raw records fall into at most about max_points even time buckets. A
    bucket is its first record, or the sum of its records for a module that
    counts events, such as `clansocket`.
    """
    await require_staff(current_user, session)

    ask = HistoryAsk(service, module, from_, to, max_points)
    records = await raw_records(session, ask) + await compact_records(session, ask)

    modules_result = await session.execute(
        text(
            "SELECT DISTINCT module_name FROM metric_records WHERE service_name = :svc"
            " UNION SELECT DISTINCT module_name FROM metric_records_compact WHERE service_name = :svc"
        ),
        {"svc": service},
    )
    modules = [row[0] for row in modules_result]

    return {
        "records": sorted(records, key=lambda r: r["recorded_at"], reverse=True),
        "modules": modules,
    }

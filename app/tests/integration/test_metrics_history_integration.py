"""The metric history of a module that counts lines, on real metric rows."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.db.models import MetricRecord, MetricRecordCompact
from app.services.clan_chat_metrics import MODULE_NAME, SERVICE_NAME

pytestmark = pytest.mark.integration

START = datetime(2026, 12, 1, tzinfo=UTC)


async def test_history_sums_all_counted_lines(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    raw = [
        (timedelta(minutes=5), {"chat": 4, "loot": 1, "total_lines": 5}),
        (timedelta(minutes=10), {"chat": 2, "total_lines": 2}),
        (timedelta(days=3), {"pet": 1, "total_lines": 1}),
    ]
    async with async_sessionmaker(seed_engine, class_=AsyncSession)() as session:
        session.add_all(
            MetricRecord(
                service_name=SERVICE_NAME,
                module_name=MODULE_NAME,
                recorded_at=START + offset,
                metrics=metrics,
            )
            for offset, metrics in raw
        )
        session.add(
            MetricRecordCompact(
                service_name=SERVICE_NAME,
                module_name=MODULE_NAME,
                date=START.date(),
                sample_count=2,
                metrics_agg={
                    "chat": {"min": 3, "max": 7, "sum": 10, "count": 2, "avg": 5}
                },
            )
        )
        await session.commit()

    resp = await staff_client.get(
        "/metrics/history",
        params={
            "service": SERVICE_NAME,
            "module": MODULE_NAME,
            "from": START.isoformat(),
            "to": (START + timedelta(days=7)).isoformat(),
        },
    )

    assert resp.status_code == 200
    assert [r["metrics"] for r in resp.json()["records"]] == [
        {"pet": 1, "total_lines": 1},
        {"chat": 6, "loot": 1, "total_lines": 7},
        {"chat": 10},
    ]

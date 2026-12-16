"""The clan chat line counts reach metric_records once across workers, on the real stores."""

from __future__ import annotations

import os

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from app.db.models import MetricRecord
from app.services.clan_chat_metrics import (
    COUNTS_KEY,
    MODULE_NAME,
    WRITE_LOCK_KEY,
    ClanChatMetricsService,
    count_line,
)

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("_truncate")]


async def test_two_workers_write_one_row(seed_engine: AsyncEngine) -> None:
    valkey = Valkey.from_url(os.environ["VALKEY_URI"])
    factory = async_sessionmaker(seed_engine, class_=AsyncSession)
    try:
        await valkey.delete(COUNTS_KEY, WRITE_LOCK_KEY)
        for kind in ("loot", "loot", "chat"):
            await count_line(valkey, kind)

        await ClanChatMetricsService(valkey, factory, worker_id="a").flush()
        await count_line(valkey, "pet")
        await ClanChatMetricsService(valkey, factory, worker_id="b").flush()
    finally:
        await valkey.delete(WRITE_LOCK_KEY)
        await valkey.aclose()

    async with factory() as session:
        rows = (
            await session.scalars(
                select(MetricRecord).where(MetricRecord.module_name == MODULE_NAME)
            )
        ).all()
    assert [row.metrics for row in rows] == [{"loot": 2, "chat": 1, "total_lines": 3}]

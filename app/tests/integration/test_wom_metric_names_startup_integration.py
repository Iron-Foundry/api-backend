"""api-backend fills wom_metric_names at start, once per pinned source version."""

from __future__ import annotations

import os

import httpx2
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from app.db.models import WomMetricName
from app.services.wom_metric_names import sources, startup_sync
from app.tests._wom_metric_sources import RUNELITE, WOM_ENUM, WOM_NAMES

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("_truncate")]

ANSWERS = {
    sources.WOM_ENUM_URL: WOM_ENUM,
    sources.WOM_NAMES_URL: WOM_NAMES,
    sources.RUNELITE_URL: RUNELITE,
}


async def test_fill_runs_once_per_pin(
    seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        asked.append(str(request.url))
        return httpx2.Response(200, text=ANSWERS[str(request.url)])

    monkeypatch.setattr(sources, "_transport", httpx2.MockTransport(answer))
    valkey = Valkey.from_url(os.environ["VALKEY_URI"])
    factory = async_sessionmaker(seed_engine, class_=AsyncSession)
    try:
        await valkey.delete(startup_sync.SOURCE_KEY, startup_sync.LOCK_KEY)
        await startup_sync.sync_on_start(valkey, factory)
        await startup_sync.sync_on_start(valkey, factory)
        pin = await valkey.get(startup_sync.SOURCE_KEY)
    finally:
        await valkey.delete(startup_sync.SOURCE_KEY)
        await valkey.aclose()

    async with factory() as session:
        count = await session.scalar(select(func.count()).select_from(WomMetricName))
    assert count and count > 0
    assert len(asked) == 3
    assert pin == startup_sync.PIN.encode()

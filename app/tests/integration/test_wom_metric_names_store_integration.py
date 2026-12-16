"""The WOM metric rows write, update and prune on the real database."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.services.wom_metric_names.matching import WomMetricNameRow
from app.services.wom_metric_names.store import row_changes, stored_rows, write_rows

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("_truncate")]

VORKATH = WomMetricNameRow("vorkath", "boss", "Vorkath", ("vork", "vorkath"))
ZULRAH = WomMetricNameRow("zulrah", "boss", "Zulrah", ("zulrah",))


async def _write(engine: AsyncEngine, rows: list[WomMetricNameRow]) -> None:
    async with AsyncSession(engine) as session:
        await write_rows(session, rows, datetime.now(UTC))
        await session.commit()


async def test_second_write_updates_and_prunes(seed_engine: AsyncEngine) -> None:
    await _write(seed_engine, [VORKATH, ZULRAH])
    renamed = WomMetricNameRow(
        "vorkath", "boss", "Vorkath", ("vork", "vorkath", "vorki")
    )

    async with AsyncSession(seed_engine) as session:
        changes = row_changes(await stored_rows(session), [renamed])
    await _write(seed_engine, [renamed])

    async with AsyncSession(seed_engine) as session:
        stored = await stored_rows(session)
    assert stored == {"vorkath": renamed}
    assert changes == [
        "change vorkath: +['vorki'] -[] name Vorkath",
        "remove zulrah",
    ]

"""Fill wom_metric_names at api-backend start, once for each pinned source version.

The table changes only when `WOM_COMMIT` or `RUNELITE_TAG` moves with a wom.py
upgrade. Valkey keeps the pin the table was last filled from, so a start with the
same pin downloads nothing. One worker of three holds the lock and does the
work. A failed fill logs its cause and the next start tries again.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from .matching import WomMetricNameRow, metric_rows
from .runelite_source import boss_aliases, skill_aliases
from .sources import RUNELITE_TAG, WOM_COMMIT, fetch_sources
from .store import write_rows
from .wom_source import wom_metric_names

SOURCE_KEY = "foundry:wom_metric_names:source"
LOCK_KEY = "foundry:wom_metric_names:lock"
LOCK_SECONDS = 300
PIN = f"{WOM_COMMIT}:{RUNELITE_TAG}"


async def planned_rows() -> list[WomMetricNameRow]:
    """The rows the pinned WOM and RuneLite sources give."""
    sources = await fetch_sources()
    return metric_rows(
        wom_metric_names(sources.wom_enum, sources.wom_names),
        boss_aliases(sources.runelite),
        skill_aliases(sources.runelite),
    )


async def sync_on_start(
    valkey: Valkey, session_factory: async_sessionmaker[AsyncSession] | None
) -> None:
    if session_factory is None:
        return
    stored = await valkey.get(SOURCE_KEY)
    if stored is not None and stored.decode() == PIN:
        return
    if not await valkey.set(LOCK_KEY, str(os.getpid()), nx=True, ex=LOCK_SECONDS):
        return
    try:
        rows = await planned_rows()
        async with session_factory() as session:
            await write_rows(session, rows, datetime.now(UTC))
            await session.commit()
        await valkey.set(SOURCE_KEY, PIN)
        logger.info("WOM metric names: {} metrics written for {}", len(rows), PIN)
    except Exception:
        logger.exception("WOM metric names: the fill failed; the next start retries")
    finally:
        await valkey.delete(LOCK_KEY)

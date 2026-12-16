"""Count the ClanSocket clan chat lines by kind, and write the counts to metric_records.

Every gunicorn worker counts into one Valkey hash, and one worker per interval
holds the write lease, takes the hash and writes it as one `clansocket` row.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
from datetime import UTC, datetime

from loguru import logger
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from app.db.models import MetricRecord

COUNTS_KEY = "foundry:clansocket:line_counts"
WRITE_LOCK_KEY = "foundry:clansocket:line_counts_lock"
FLUSH_INTERVAL = 300
SERVICE_NAME = "api-backend"
MODULE_NAME = "clansocket"


async def count_line(valkey: Valkey, kind: str) -> None:
    await valkey.hincrby(COUNTS_KEY, kind, 1)  # type: ignore[misc]


async def take_counts(valkey: Valkey) -> dict[str, int]:
    """The counts since the last take, read and cleared in one transaction."""
    async with valkey.pipeline(transaction=True) as pipe:
        pipe.hgetall(COUNTS_KEY)
        pipe.delete(COUNTS_KEY)
        raw, _deleted = await pipe.execute()
    counts = {key.decode(): int(value) for key, value in raw.items()}
    if counts:
        counts["total_lines"] = sum(counts.values())
    return counts


class ClanChatMetricsService:
    def __init__(
        self,
        valkey: Valkey,
        session_factory: async_sessionmaker[AsyncSession] | None,
        worker_id: str = "",
    ) -> None:
        self._valkey = valkey
        self._session_factory = session_factory
        self._worker_id = worker_id or str(os.getpid())
        self._task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        self._task = asyncio.create_task(self._loop(), name="clan-chat-metrics")
        logger.info("ClanChatMetricsService started (interval={}s)", FLUSH_INTERVAL)

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        logger.info("ClanChatMetricsService stopped")

    async def _loop(self) -> None:
        while True:
            await asyncio.sleep(FLUSH_INTERVAL)
            try:
                await self.flush()
            except Exception:
                logger.exception("ClanChatMetricsService: flush failed")

    async def flush(self) -> None:
        """Write the counts as one row when this worker holds the interval's lease."""
        if self._session_factory is None:
            return
        won = await self._valkey.set(
            WRITE_LOCK_KEY, self._worker_id, nx=True, ex=FLUSH_INTERVAL - 5
        )
        if not won:
            return
        counts = await take_counts(self._valkey)
        if not counts:
            return
        async with self._session_factory() as session:
            await session.execute(
                pg_insert(MetricRecord).values(
                    service_name=SERVICE_NAME,
                    module_name=MODULE_NAME,
                    recorded_at=datetime.now(UTC),
                    metrics=counts,
                )
            )
            await session.commit()

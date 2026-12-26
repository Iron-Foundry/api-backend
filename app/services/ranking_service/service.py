"""Background service that fetches WOM player snapshots and ranks the clan."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime
from typing import Any

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import PlayerSnapshot
from app.services.goal_carry import update_carried_goals
from app.services.http.wom import WiseOldManHandler
from app.services.http.wom_queue import WomPriority
from app.services.member_goals import update_tracked_goals

from ._parse import build_snapshot_rows
from ._store import store_ranking_run
from ._stored_config import parse_config, read_config
from .config import _WOM_DISCORD_CONTACT, POLL_INTERVAL
from .scoring import rank_from_snapshots


class RankingService:
    """Fetches WOM player snapshots and ranks the clan once per hour."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None,
        group_id: int,
        api_key: str | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._group_id = group_id
        self._api_key = api_key
        self._task: asyncio.Task[None] | None = None
        self._run_event = asyncio.Event()
        self._run_active: bool = False
        self.last_run_at: datetime | None = None
        self.last_run_count: int = 0
        self.last_error: str | None = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    @property
    def run_active(self) -> bool:
        return self._run_active

    async def start(self) -> None:
        self._task = asyncio.create_task(self._poll_loop(), name="ranking-service")
        logger.info(
            "RankingService started (group_id={}, poll_interval={}s)",
            self._group_id,
            POLL_INTERVAL,
        )

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        logger.info("RankingService stopped")

    def run_now(self) -> bool:
        """Trigger an immediate ranking run. Returns False if already running."""
        if self._run_active:
            return False
        self._run_event.set()
        return True

    async def _poll_loop(self) -> None:
        while True:
            self._run_event.clear()
            self._run_active = True
            try:
                await self._refresh()
            except Exception as exc:
                self.last_error = str(exc)
                logger.warning("RankingService._refresh error: {}", exc)
            finally:
                self._run_active = False
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._run_event.wait(), timeout=POLL_INTERVAL)

    async def _refresh(self) -> None:
        if self._session_factory is None:
            logger.warning("RankingService: no session_factory - skipping")
            return

        async with self._session_factory() as session:
            config = await read_config(session)
        logger.info("RankingService: fetching group {} from WOM", self._group_id)

        async with WiseOldManHandler(
            api_key=self._api_key,
            discord_contact=_WOM_DISCORD_CONTACT,
            priority=WomPriority.LOW,
        ) as wom:
            logger.info(
                "RankingService: fetching bulk hiscores for group {}", self._group_id
            )
            bulk = await wom.get_group_bulk_hiscores(self._group_id)

        logger.info(
            "RankingService: received {} player entries from bulk hiscores", len(bulk)
        )

        now = datetime.now(UTC)
        cleaned, snapshot_rows = build_snapshot_rows(
            bulk, {m.name for m in config.skills}, now
        )

        ranked = rank_from_snapshots(cleaned, config)

        async with self._session_factory() as session:
            await store_ranking_run(session, snapshot_rows, ranked, now)
            await session.commit()

        self.last_run_at = now
        self.last_run_count = len(ranked)
        self.last_error = None
        logger.info("RankingService: ranked {} players", len(ranked))
        await update_carried_goals(self._session_factory, now)
        await update_tracked_goals(self._session_factory, now)

    async def rank_from_config(
        self, config_override: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Re-rank using stored snapshots and a given config dict. No DB writes."""
        if self._session_factory is None:
            return []
        config = parse_config(config_override)
        async with self._session_factory() as session:
            result = await session.execute(
                select(PlayerSnapshot.rsn, PlayerSnapshot.skills, PlayerSnapshot.bosses)
            )
            snapshots = [
                {"rsn": row.rsn, "skills": row.skills, "bosses": row.bosses}
                for row in result
            ]
        return rank_from_snapshots(snapshots, config)

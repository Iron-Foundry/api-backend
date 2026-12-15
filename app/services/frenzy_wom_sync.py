"""Background service: the active frenzy event's tracked progress from its WOM competition."""

from __future__ import annotations

import asyncio
import contextlib
import os

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent
from app.routers.frenzy._discord_standings import publish_standings
from app.routers.frenzy._game_lines import broadcast_progress
from app.routers.frenzy._wom_read_gap import claim_read
from app.routers.frenzy._wom_sync import sync_event_progress
from app.services.http import WiseOldManHandler, WomPriority

POLL_SECONDS = 300


class FrenzyWomSyncService:
    """Reads each active frenzy event's competition once its 30-minute read gap has passed.

    The gap is one Valkey key per competition, so the gunicorn workers and the staff
    Sync button share it, and WOM sees at most one read per 30 minutes.
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None,
        valkey: Valkey,
        group_key: str | None,
    ) -> None:
        self._session_factory = session_factory
        self._valkey = valkey
        self._group_key = group_key
        self._task: asyncio.Task[None] | None = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        self._task = asyncio.create_task(self._poll_loop(), name="frenzy-wom-sync")
        logger.info("FrenzyWomSyncService started (poll={}s)", POLL_SECONDS)

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        logger.info("FrenzyWomSyncService stopped")

    async def _poll_loop(self) -> None:
        while True:
            try:
                await self._sync_active()
            except Exception as exc:
                # The next poll retries; one failed WOM read must not end the loop.
                logger.warning("FrenzyWomSyncService: sync failed - {}", exc)
            await asyncio.sleep(POLL_SECONDS)

    async def _sync_active(self) -> None:
        if not self._session_factory:
            return
        async with self._session_factory() as session:
            rows = await session.execute(
                select(FrenzyEvent.id, FrenzyEvent.wom_comp_id)
                .where(
                    FrenzyEvent.is_active.is_(True),
                    FrenzyEvent.wom_comp_id.is_not(None),
                )
                .order_by(FrenzyEvent.id)
            )
            targets = [(event_id, comp_id) for event_id, comp_id in rows.tuples()]
            async with WiseOldManHandler(
                api_key=os.getenv("WOM_API_KEY"),
                discord_contact=os.getenv("WOM_DISCORD_CONTACT"),
                priority=WomPriority.NORMAL,
            ) as wom:
                for event_id, comp_id in targets:
                    if comp_id is None or not await claim_read(self._valkey, comp_id):
                        continue
                    try:
                        await self._sync_event(session, event_id, wom)
                    except Exception as exc:
                        # Events share no state, so one failed event must not skip the rest.
                        await session.rollback()
                        logger.warning(
                            "FrenzyWomSyncService: event {} failed - {}", event_id, exc
                        )

    async def _sync_event(
        self, session: AsyncSession, event_id: int, wom: WiseOldManHandler
    ) -> None:
        event = await session.get(FrenzyEvent, event_id)
        if event is None:
            return
        teams = await sync_event_progress(session, event, wom, self._group_key)
        await session.commit()
        await publish_standings(session, self._valkey, event_id)
        await broadcast_progress(session, event_id)
        logger.info("FrenzyWomSyncService: event {} synced, {} teams", event_id, teams)

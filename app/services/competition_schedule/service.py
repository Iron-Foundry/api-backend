"""Background service driving the rolling competition schedule state machine."""

from __future__ import annotations

import asyncio
import contextlib

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from ._polls import PollSteps
from ._results import ResultSteps
from ._state import now_utc
from ._subscriber import SubscriberSteps
from .repository import (
    get_active_run_for_schedule,
    get_active_schedules,
    get_runs_in_statuses,
)

_TICK_INTERVAL = 60  # seconds
_POLL_ACK_GRACE = 120  # seconds before republishing unacknowledged poll


class CompetitionScheduleService(PollSteps, ResultSteps, SubscriberSteps):
    """Drives the rolling competition schedule: polls -> WOM comps -> announcements."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None,
        valkey: Valkey,
        group_id: int,
        group_key: str,
        api_key: str | None = None,
        discord_contact: str | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._valkey = valkey
        self._group_id = group_id
        self._group_key = group_key
        self._api_key = api_key
        self._discord_contact = discord_contact
        self._tick_task: asyncio.Task[None] | None = None
        self._sub_task: asyncio.Task[None] | None = None

    @property
    def is_running(self) -> bool:
        return self._tick_task is not None and not self._tick_task.done()

    async def start(self) -> None:
        self._tick_task = asyncio.create_task(
            self._tick_loop(), name="comp-schedule-tick"
        )
        self._sub_task = asyncio.create_task(
            self._subscriber_loop(), name="comp-schedule-sub"
        )
        logger.info("CompetitionScheduleService started")

    async def stop(self) -> None:
        for task in (self._tick_task, self._sub_task):
            if task:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
        logger.info("CompetitionScheduleService stopped")

    async def _tick_loop(self) -> None:
        while True:
            try:
                await self._tick()
            except Exception as exc:
                logger.warning("CompetitionScheduleService tick error: {}", exc)
            await asyncio.sleep(_TICK_INTERVAL)

    async def _tick(self) -> None:
        if not self._session_factory:
            return
        async with self._session_factory() as session:
            now = now_utc()

            # Fire polls for schedules whose next_poll_at has passed
            schedules = await get_active_schedules(session)
            for sched in schedules:
                if sched.next_poll_at is None or sched.next_poll_at > now:
                    continue
                existing = await get_active_run_for_schedule(session, sched.id)
                if existing is None:
                    await self._fire_poll(session, sched, now)
                elif (
                    existing.status == "pending_poll"
                    and existing.poll_starts_at is None
                ):
                    # Stuck pending_poll (fire_poll crashed before publish) - retry
                    await self._fire_existing_run(session, sched, existing, now)

            # Republish create_poll for poll_active runs not yet acknowledged by bot;
            # signal close for overdue polls whose Discord message is known
            poll_active = await get_runs_in_statuses(session, ["poll_active"])
            for run in poll_active:
                if (
                    run.discord_poll_message_id is None
                    and run.poll_starts_at is not None
                    and (now - run.poll_starts_at).total_seconds() > _POLL_ACK_GRACE
                ):
                    await self._republish_poll(session, run)
                elif (
                    run.discord_poll_message_id is not None
                    and run.poll_ends_at is not None
                    and run.poll_ends_at <= now
                ):
                    await self._request_poll_close(session, run)

            # Handle competition_pending: create WOM competition
            pending = await get_runs_in_statuses(session, ["competition_pending"])
            for run in pending:
                await self._create_wom_competition(session, run)

            # Handle competition_active: check if ended, announce
            active = await get_runs_in_statuses(session, ["competition_active"])
            for run in active:
                if run.competition_ends_at and run.competition_ends_at <= now:
                    await self._announce_results(session, run)

            await session.commit()

"""The poll steps of the competition schedule: fire, recover, republish and close a poll."""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.competition_schedule import (
    CompetitionSchedule,
    ScheduledCompetitionRun,
)
from app.services.wiki_icons import metric_icon_url

from ._state import CH_CLOSE_POLL, CH_CREATE_POLL, ScheduleState, now_utc, schedule_of
from .ballot_tokens import resolve_token_config
from .repository import create_run, update_run, update_schedule


class PollSteps(ScheduleState):
    async def _build_poll_payload(
        self,
        session: AsyncSession,
        run: ScheduledCompetitionRun,
        sched: CompetitionSchedule,
        poll_ends_at: datetime,
    ) -> str:
        raw_options = run.poll_options_override or sched.poll_options or []
        options = [
            {**opt, "icon_url": metric_icon_url(opt.get("metric", ""))}
            for opt in raw_options
        ]
        config = await resolve_token_config(session, sched)
        return json.dumps(
            {
                "run_id": run.id,
                "channel_id": sched.poll_channel_id,
                "options": options,
                "poll_duration_hours": sched.poll_duration_hours,
                "title": sched.name,
                "poll_version": sched.poll_version,
                "vote_cost": config["vote_cost"],
                "poll_ends_at_unix": int(poll_ends_at.timestamp()),
            }
        )

    async def _fire_poll(
        self, session: AsyncSession, sched: CompetitionSchedule, now: datetime
    ) -> None:
        run = await create_run(session, sched.id)
        poll_ends_at = now + timedelta(hours=sched.poll_duration_hours)
        payload = await self._build_poll_payload(session, run, sched, poll_ends_at)
        await self._valkey.publish(CH_CREATE_POLL, payload)
        await update_run(
            session,
            run,
            status="poll_active",
            poll_starts_at=now,
            poll_ends_at=poll_ends_at,
        )
        next_poll = now + timedelta(days=sched.recurrence_days)
        await update_schedule(session, sched, next_poll_at=next_poll)
        logger.info(
            "CompetitionScheduleService: fired poll for schedule {} run {}",
            sched.id,
            run.id,
        )

    async def _fire_existing_run(
        self,
        session: AsyncSession,
        sched: CompetitionSchedule,
        run: ScheduledCompetitionRun,
        now: datetime,
    ) -> None:
        """Fire a pending_poll run that was created but never published (crash recovery)."""
        poll_ends_at = now + timedelta(hours=sched.poll_duration_hours)
        payload = await self._build_poll_payload(session, run, sched, poll_ends_at)
        await self._valkey.publish(CH_CREATE_POLL, payload)
        await update_run(
            session,
            run,
            status="poll_active",
            poll_starts_at=now,
            poll_ends_at=poll_ends_at,
        )
        logger.info(
            "CompetitionScheduleService: recovered stuck pending_poll run {} for schedule {}",
            run.id,
            sched.id,
        )

    async def _republish_poll(
        self, session: AsyncSession, run: ScheduledCompetitionRun
    ) -> None:
        sched = await schedule_of(session, run)
        if not sched:
            return
        poll_ends_at = run.poll_ends_at or now_utc()
        payload = await self._build_poll_payload(session, run, sched, poll_ends_at)
        await self._valkey.publish(CH_CREATE_POLL, payload)
        logger.info(
            "CompetitionScheduleService: republished create_poll for unacknowledged run {}",
            run.id,
        )

    async def _request_poll_close(
        self, session: AsyncSession, run: ScheduledCompetitionRun
    ) -> None:
        sched = await schedule_of(session, run)
        if not sched:
            return
        effective_options = run.poll_options_override or sched.poll_options or []
        payload = json.dumps(
            {
                "run_id": run.id,
                "channel_id": run.discord_poll_channel_id,
                "message_id": run.discord_poll_message_id,
                "options": effective_options,
                "poll_version": sched.poll_version,
                "title": sched.name,
            }
        )
        await self._valkey.publish(CH_CLOSE_POLL, payload)
        logger.info(
            "CompetitionScheduleService: requested poll close for overdue run {}",
            run.id,
        )

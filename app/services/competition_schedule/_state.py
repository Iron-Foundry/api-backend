"""The shared state, Valkey channels and clock of the competition schedule service."""

from __future__ import annotations

import os
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from app.db.models.competition_schedule import (
    CompetitionSchedule,
    ScheduledCompetitionRun,
)

VALKEY_URI = os.getenv("VALKEY_URI", "redis://localhost:6379")

CH_CREATE_POLL = "foundry:comp_schedule:create_poll"
CH_POLL_POSTED = "foundry:comp_schedule:poll_posted"
CH_POLL_RESULT = "foundry:comp_schedule:poll_result"
CH_CLOSE_POLL = "foundry:comp_schedule:close_poll"
CH_ANNOUNCE = "foundry:comp_schedule:announce_results"


def now_utc() -> datetime:
    return datetime.now(tz=UTC)


async def schedule_of(
    session: AsyncSession, run: ScheduledCompetitionRun
) -> CompetitionSchedule | None:
    """The schedule a run belongs to, or None when it was removed."""
    return (
        await session.execute(
            select(CompetitionSchedule).where(CompetitionSchedule.id == run.schedule_id)
        )
    ).scalar_one_or_none()


class ScheduleState:
    """The attributes the schedule service's step mixins read."""

    _session_factory: async_sessionmaker[AsyncSession] | None
    _valkey: Valkey
    _group_id: int
    _group_key: str
    _api_key: str | None
    _discord_contact: str | None

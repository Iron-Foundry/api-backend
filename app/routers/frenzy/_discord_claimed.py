"""The Discord ids other frenzy events hold, which a setup must never claim."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyDiscordEvent, FrenzyDiscordTeam, FrenzyTeam


async def claimed_ids(session: AsyncSession, event_id: int) -> list[str]:
    """Every object id recorded for another event, as strings, sorted."""
    ids: set[int | None] = set()
    events = await session.execute(
        select(FrenzyDiscordEvent).where(FrenzyDiscordEvent.event_id != event_id)
    )
    for info in events.scalars():
        ids.update(
            (
                info.category_id,
                info.rules_channel_id,
                info.standings_channel_id,
                info.announcements_channel_id,
            )
        )
    teams = await session.execute(
        select(FrenzyDiscordTeam)
        .join(FrenzyTeam, FrenzyTeam.id == FrenzyDiscordTeam.team_id)
        .where(FrenzyTeam.event_id != event_id)
    )
    for link in teams.scalars():
        ids.update(
            (
                link.role_id,
                link.category_id,
                link.general_channel_id,
                link.planning_channel_id,
                link.drops_channel_id,
                *link.voice_channel_ids,
            )
        )
    return sorted(str(i) for i in ids if i is not None)

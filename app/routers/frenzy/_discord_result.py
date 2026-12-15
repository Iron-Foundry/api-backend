"""Storing the ids discord-server reports for a frenzy event."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyDiscordEvent, FrenzyDiscordTeam

from ._discord_payload import event_teams, team_links
from .discord_schemas import FrenzyDiscordResult


async def record_result(
    session: AsyncSession, event_id: int, result: FrenzyDiscordResult
) -> None:
    """Make the stored ids equal the bot's report. A cleared report removes the rows."""
    team_ids = [t.id for t in await event_teams(session, event_id)]
    if result.is_cleared():
        await session.execute(
            delete(FrenzyDiscordTeam).where(FrenzyDiscordTeam.team_id.in_(team_ids))
        )
        await session.execute(
            delete(FrenzyDiscordEvent).where(FrenzyDiscordEvent.event_id == event_id)
        )
        return
    now = datetime.now(UTC)
    info = await session.get(FrenzyDiscordEvent, event_id)
    if info is None:
        info = FrenzyDiscordEvent(event_id=event_id, updated_at=now)
        session.add(info)
    info.category_id = result.category_id
    info.rules_channel_id = result.rules_channel_id
    info.standings_channel_id = result.standings_channel_id
    info.announcements_channel_id = result.announcements_channel_id
    info.rules_message_id = result.rules_message_id
    info.updated_at = now
    links = await team_links(session, team_ids)
    for team in result.teams:
        if team.team_id not in team_ids:
            continue
        link = links.get(team.team_id)
        if link is None:
            link = FrenzyDiscordTeam(team_id=team.team_id, updated_at=now)
            session.add(link)
        link.role_id = team.role_id
        link.category_id = team.category_id
        link.general_channel_id = team.general_channel_id
        link.planning_channel_id = team.planning_channel_id
        link.drops_channel_id = team.drops_channel_id
        link.voice_channel_ids = team.voice_channel_ids
        link.updated_at = now

"""The standings command: the ranked points the bot draws into #frenzy-standings."""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyDiscordEvent, FrenzyEvent, FrenzyTemplate

from ._discord_payload import publish, sync_if_provisioned
from ._points import round_half_up
from ._standings import ranked_teams


def _opt(value: int | None) -> str | None:
    return str(value) if value is not None else None


async def standings_command(
    session: AsyncSession, event: FrenzyEvent, info: FrenzyDiscordEvent
) -> dict[str, Any]:
    template = await session.get(FrenzyTemplate, event.template_id)
    teams = await ranked_teams(session, event, template) if template else []
    return {
        "action": "standings",
        "event_id": str(event.id),
        "event_name": event.name,
        "standings_channel_id": _opt(info.standings_channel_id),
        "standings_message_id": _opt(info.standings_message_id),
        "teams": [
            {
                "name": team["name"],
                "colour_index": team["colour_index"],
                "total_points": round_half_up(team["total_points"]),
                "pending_points": round_half_up(team["pending_points"]),
            }
            for team in teams
        ],
    }


async def publish_standings(
    session: AsyncSession, valkey: Valkey, event_id: int
) -> bool:
    """Ask the bot to redraw the standings card, when the event has the channel.

    Call it after any change to a team's points, pending points or name.
    """
    info = await session.get(FrenzyDiscordEvent, event_id)
    event = await session.get(FrenzyEvent, event_id)
    if event is None or info is None or info.standings_channel_id is None:
        return False
    await publish(valkey, await standings_command(session, event, info))
    return True


async def sync_and_redraw(session: AsyncSession, valkey: Valkey, event_id: int) -> None:
    """Sync the channels, then redraw the standings: for a change to the team set."""
    await sync_if_provisioned(session, valkey, event_id)
    await publish_standings(session, valkey, event_id)

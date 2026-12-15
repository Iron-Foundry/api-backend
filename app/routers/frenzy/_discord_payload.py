"""The commands api-backend publishes for discord-server to shape a frenzy event.

Every command carries the full desired shape, never a diff, so setup and sync
are one idempotent pass on the bot side. Ids that exist ride along, so the bot
renames objects in place.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyDiscordEvent, FrenzyDiscordTeam, FrenzyEvent, FrenzyTeam

from ._discord_claimed import claimed_ids
from ._draft_view import event_signups

COMMAND_CHANNEL = "foundry:frenzy_discord"


def _opt(value: int | None) -> str | None:
    return str(value) if value is not None else None


async def event_teams(session: AsyncSession, event_id: int) -> list[FrenzyTeam]:
    rows = await session.execute(
        select(FrenzyTeam)
        .where(FrenzyTeam.event_id == event_id)
        .order_by(FrenzyTeam.sort_order, FrenzyTeam.id)
    )
    return list(rows.scalars())


async def team_links(
    session: AsyncSession, team_ids: list[int]
) -> dict[int, FrenzyDiscordTeam]:
    rows = await session.execute(
        select(FrenzyDiscordTeam).where(FrenzyDiscordTeam.team_id.in_(team_ids))
    )
    return {row.team_id: row for row in rows.scalars()}


def team_ids_payload(team_id: int, link: FrenzyDiscordTeam | None) -> dict[str, Any]:
    """The ids of one team's objects, as the bot reads them."""
    return {
        "team_id": str(team_id),
        "role_id": _opt(link.role_id) if link else None,
        "category_id": _opt(link.category_id) if link else None,
        "general_channel_id": _opt(link.general_channel_id) if link else None,
        "planning_channel_id": _opt(link.planning_channel_id) if link else None,
        "drops_channel_id": _opt(link.drops_channel_id) if link else None,
        "voice_channel_ids": [str(v) for v in link.voice_channel_ids] if link else [],
    }


async def build_command(
    session: AsyncSession, event: FrenzyEvent, action: str
) -> dict[str, Any]:
    info = await session.get(FrenzyDiscordEvent, event.id)
    teams = await event_teams(session, event.id)
    links = await team_links(session, [t.id for t in teams])
    rosters: dict[int, list[str]] = {}
    for signup in await event_signups(session, event.id):
        if signup.team_id is not None:
            rosters.setdefault(signup.team_id, []).append(str(signup.discord_user_id))
    return {
        "action": action,
        "event_id": str(event.id),
        "event_name": event.name,
        "rules": event.rules or "",
        "category_id": _opt(info.category_id) if info else None,
        "rules_channel_id": _opt(info.rules_channel_id) if info else None,
        "standings_channel_id": _opt(info.standings_channel_id) if info else None,
        "announcements_channel_id": (
            _opt(info.announcements_channel_id) if info else None
        ),
        "rules_message_id": _opt(info.rules_message_id) if info else None,
        "claimed_ids": await claimed_ids(session, event.id),
        "teams": [
            {
                **team_ids_payload(t.id, links.get(t.id)),
                "name": t.name,
                "slug": t.slug,
                "member_user_ids": rosters.get(t.id, []),
            }
            for t in teams
        ],
    }


async def publish(valkey: Valkey, command: dict[str, Any]) -> None:
    await valkey.publish(COMMAND_CHANNEL, json.dumps(command))


async def is_provisioned(session: AsyncSession, event_id: int) -> bool:
    info = await session.get(FrenzyDiscordEvent, event_id)
    return info is not None and info.category_id is not None


async def sync_if_provisioned(
    session: AsyncSession, valkey: Valkey, event_id: int
) -> bool:
    """Push the event's shape to Discord when the event has its channels.

    Call it after any change to a team name, a roster or the rules. A missed
    sync leaves a member holding the role of a team they left.
    """
    event = await session.get(FrenzyEvent, event_id)
    if event is None or not await is_provisioned(session, event_id):
        return False
    await publish(valkey, await build_command(session, event, "sync"))
    return True


async def remove_team_objects(
    session: AsyncSession, valkey: Valkey, event_id: int, team_ids: list[int]
) -> None:
    """Delete the Discord objects of teams that are about to be deleted.

    A sync only creates and renames, so a deleted team keeps its category and
    role unless this runs before the team row goes.
    """
    if not team_ids or not await is_provisioned(session, event_id):
        return
    links = await team_links(session, team_ids)
    for team_id in team_ids:
        await publish(
            valkey,
            {
                "action": "teardown_team",
                "event_id": str(event_id),
                "team": team_ids_payload(team_id, links.get(team_id)),
            },
        )

"""Staff routes that build, refresh and remove a frenzy event's Discord channels.

discord-server does the work: each route publishes one command, and the bot
reports the ids it holds to the callbacks in `discord_reports.py`.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent
from app.dependencies import get_session, get_valkey
from app.services.page_permissions import require_page_permission

from ._discord_payload import (
    build_command,
    event_teams,
    is_provisioned,
    publish,
    team_links,
)
from .discord_schemas import FrenzyDiscordQueued, FrenzyDiscordStatus

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


async def event_or_404(session: AsyncSession, event_id: int) -> FrenzyEvent:
    event = await session.get(FrenzyEvent, event_id)
    if event is None:
        raise HTTPException(404, "Event not found.")
    return event


async def _queue(
    session: AsyncSession, valkey: Valkey, event_id: int, action: str
) -> FrenzyDiscordQueued:
    event = await event_or_404(session, event_id)
    provisioned = await is_provisioned(session, event_id)
    if action == "setup" and provisioned:
        raise HTTPException(409, "Discord channels exist. Tear them down first.")
    if action != "setup" and not provisioned:
        raise HTTPException(409, "This event has no Discord channels.")
    if action == "setup" and not await event_teams(session, event_id):
        raise HTTPException(409, "Draw the teams before setting up Discord.")
    await publish(valkey, await build_command(session, event, action))
    return FrenzyDiscordQueued(queued=action)


@router.get("/events/{event_id}/discord")
async def discord_status(
    event_id: int, session: AsyncSession = Depends(get_session), _perm: None = _PERM
) -> FrenzyDiscordStatus:
    await event_or_404(session, event_id)
    team_ids = [t.id for t in await event_teams(session, event_id)]
    links = await team_links(session, team_ids)
    return FrenzyDiscordStatus(
        provisioned=await is_provisioned(session, event_id),
        team_count=len(team_ids),
        provisioned_team_count=sum(1 for v in links.values() if v.category_id),
    )


@router.post("/events/{event_id}/discord/setup")
async def setup_discord(
    event_id: int,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> FrenzyDiscordQueued:
    """Ask discord-server to build the info category and one category per team."""
    return await _queue(session, valkey, event_id, "setup")


@router.post("/events/{event_id}/discord/sync")
async def sync_discord(
    event_id: int,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> FrenzyDiscordQueued:
    """Push the team names, rosters and rules onto the existing objects."""
    return await _queue(session, valkey, event_id, "sync")


@router.post("/events/{event_id}/discord/teardown")
async def teardown_discord(
    event_id: int,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> FrenzyDiscordQueued:
    """Ask discord-server to delete every object it made for this event."""
    return await _queue(session, valkey, event_id, "teardown")

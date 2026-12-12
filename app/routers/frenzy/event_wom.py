"""Staff routes that read Wise Old Man: the event's teams and dates, the leaderboards."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzyTemplate
from app.dependencies import get_session, get_valkey
from app.services.http import WiseOldManHandler
from app.services.page_permissions import require_page_permission

from ._constants import (
    _LB_FRESH_KEY,
    _WOM_API_KEY,
    _WOM_DISCORD_CONTACT,
    _WOM_GROUP_KEY,
)
from ._discord_standings import sync_and_redraw
from ._osrs_cache import _build_lb_cache
from ._wom_read_gap import claim_read, minutes_to_next_read
from ._wom_roster import load_roster
from ._wom_sync import (
    WomKeyMissingError,
    apply_wom_progress,
    competition_details,
    needed_metrics,
    push_teams,
)

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


@router.post("/events/{event_id}/sync-wom")
async def sync_event_from_wom(
    event_id: int,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> dict[str, Any]:
    """Sync the linked competition: our metrics and teams to WOM, its dates and gains to us.

    Adds any metric the card's tracked activities and milestones or the leaderboards
    need, and gives a team competition our teams and players when they differ. 409
    when WOM needs a change and no group key is set. 429 when the competition was
    read in the last 30 minutes, by this route or the background sync.
    """
    event = (
        await session.execute(select(FrenzyEvent).where(FrenzyEvent.id == event_id))
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "Event not found.")
    if not event.wom_comp_id:
        raise HTTPException(400, "Event has no WOM competition ID set.")
    template = await session.get(FrenzyTemplate, event.template_id)
    if template is None:
        raise HTTPException(409, "The event has no card.")
    if not await claim_read(valkey, event.wom_comp_id):
        wait = await minutes_to_next_read(valkey, event.wom_comp_id)
        raise HTTPException(
            429, f"Synced in the last 30 minutes. Try again in {wait} min."
        )

    needed = needed_metrics(event, template)
    async with WiseOldManHandler(
        api_key=_WOM_API_KEY, discord_contact=_WOM_DISCORD_CONTACT, timeout=15.0
    ) as wom:
        try:
            comp = await competition_details(
                wom, event.wom_comp_id, needed, _WOM_GROUP_KEY
            )
            comp = await push_teams(session, event, wom, comp, _WOM_GROUP_KEY)
        except WomKeyMissingError as exc:
            raise HTTPException(409, str(exc)) from exc

    if comp.get("startsAt"):
        event.starts_at = datetime.fromisoformat(
            comp["startsAt"].replace("Z", "+00:00")
        )
    if comp.get("endsAt"):
        event.ends_at = datetime.fromisoformat(comp["endsAt"].replace("Z", "+00:00"))
    event.updated_at = datetime.now(UTC)

    await apply_wom_progress(session, event, template, comp)
    teams = {team.name for _, team in await load_roster(session, event_id)}
    await session.commit()
    await sync_and_redraw(session, valkey, event_id)
    return {
        "starts_at": event.starts_at.isoformat() if event.starts_at else None,
        "ends_at": event.ends_at.isoformat() if event.ends_at else None,
        "teams_synced": len(teams),
    }


@router.post("/leaderboards/refresh")
async def refresh_leaderboards(
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> dict[str, Any]:
    """Recompute the cached frenzy leaderboards in the background."""
    await valkey.delete(_LB_FRESH_KEY)
    event = (
        await session.execute(
            select(FrenzyEvent).where(FrenzyEvent.is_active.is_(True))
        )
    ).scalar_one_or_none()
    metrics: list[str] = event.leaderboard_metrics if event else []
    wom_comp_id: int | None = event.wom_comp_id if event else None
    background_tasks.add_task(_build_lb_cache, valkey, wom_comp_id, metrics)
    return {"ok": True}

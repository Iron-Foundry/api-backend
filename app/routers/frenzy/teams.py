from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzyTeam
from app.dependencies import get_session, get_valkey
from app.services.page_permissions import require_page_permission

from ._discord_payload import remove_team_objects, sync_if_provisioned
from ._discord_standings import publish_standings, sync_and_redraw
from .schemas import TeamBody, TeamPatch

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


@router.post("/events/{event_id}/teams", status_code=201)
async def add_team(
    event_id: int,
    body: TeamBody,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> dict[str, Any]:
    """Add a team to a frenzy event."""
    event = (
        await session.execute(select(FrenzyEvent).where(FrenzyEvent.id == event_id))
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "Event not found.")

    existing = (
        await session.execute(
            select(FrenzyTeam).where(
                FrenzyTeam.event_id == event_id, FrenzyTeam.slug == body.slug
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            409, f"Team with slug '{body.slug}' already exists in this event."
        )

    now = datetime.now(UTC)
    team = FrenzyTeam(
        event_id=event_id,
        name=body.name,
        slug=body.slug,
        icon_url=body.icon_url,
        sort_order=body.sort_order,
        participants=[],
        item_progress={},
        activity_progress={},
        milestone_progress={},
        updated_at=now,
    )
    session.add(team)
    await session.commit()
    await sync_and_redraw(session, valkey, event_id)
    return {"id": team.id, "slug": team.slug}


@router.patch("/events/{event_id}/teams/{team_slug}")
async def patch_team(
    event_id: int,
    team_slug: str,
    body: TeamPatch,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> dict[str, Any]:
    """Rename a team or change its roster."""
    team = (
        await session.execute(
            select(FrenzyTeam).where(
                FrenzyTeam.event_id == event_id, FrenzyTeam.slug == team_slug
            )
        )
    ).scalar_one_or_none()
    if team is None:
        raise HTTPException(404, "Team not found.")

    if body.name is not None:
        team.name = body.name
    if body.icon_url is not None:
        team.icon_url = body.icon_url
    if body.sort_order is not None:
        team.sort_order = body.sort_order
    if body.item_progress is not None:
        team.item_progress = body.item_progress
    if body.activity_progress is not None:
        team.activity_progress = body.activity_progress
    if body.milestone_progress is not None:
        team.milestone_progress = body.milestone_progress
    team.updated_at = datetime.now(UTC)
    await session.commit()
    if body.name is not None:
        await sync_if_provisioned(session, valkey, event_id)
    await publish_standings(session, valkey, event_id)
    return {"ok": True}


@router.delete("/events/{event_id}/teams/{team_slug}")
async def delete_team(
    event_id: int,
    team_slug: str,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> dict[str, Any]:
    """Remove a team along with its submissions, points and Discord objects."""
    team = (
        await session.execute(
            select(FrenzyTeam).where(
                FrenzyTeam.event_id == event_id, FrenzyTeam.slug == team_slug
            )
        )
    ).scalar_one_or_none()
    if team is None:
        raise HTTPException(404, "Team not found.")
    await remove_team_objects(session, valkey, event_id, [team.id])
    await session.delete(team)
    await session.commit()
    await publish_standings(session, valkey, event_id)
    return {"ok": True}

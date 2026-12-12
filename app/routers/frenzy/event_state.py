"""Staff routes that change a frenzy event's settings, choose which event runs, and delete one."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzyTeam
from app.dependencies import get_session, get_valkey
from app.services.page_permissions import require_page_permission

from ._discord_payload import sync_if_provisioned
from .schemas import EventPatch

router = APIRouter()


async def relink_wom_competition(
    session: AsyncSession, event: FrenzyEvent, comp_id: int | None
) -> None:
    """Link the event to `comp_id`, or to none, and drop the old competition's gains.

    The next sync of the new competition writes the teams' gains again.
    """
    event.wom_comp_id = comp_id
    await session.execute(
        update(FrenzyTeam)
        .where(FrenzyTeam.event_id == event.id)
        .values(wom_progress={})
    )


_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


@router.patch("/events/{event_id}")
async def patch_event(
    event_id: int,
    body: EventPatch,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> dict[str, Any]:
    """Update an event's schedule, settings, rules, feed webhook, or WOM competition."""
    event = (
        await session.execute(select(FrenzyEvent).where(FrenzyEvent.id == event_id))
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "Event not found.")

    if body.name is not None:
        event.name = body.name
    if body.signups_open is not None:
        event.signups_open = body.signups_open
    if "wom_comp_id" in body.model_fields_set and body.wom_comp_id != event.wom_comp_id:
        await relink_wom_competition(session, event, body.wom_comp_id)
    if body.leaderboard_metrics is not None:
        event.leaderboard_metrics = body.leaderboard_metrics
    if body.trusted_sources is not None:
        event.trusted_sources = body.trusted_sources
    if body.starts_at is not None:
        event.starts_at = body.starts_at
    if body.ends_at is not None:
        event.ends_at = body.ends_at
    if body.rules is not None:
        event.rules = body.rules.strip() or None
    if body.feed_webhook_url is not None:
        event.feed_webhook_url = body.feed_webhook_url or None
    event.updated_at = datetime.now(UTC)
    await session.commit()
    if body.name is not None or body.rules is not None:
        await sync_if_provisioned(session, valkey, event_id)
    return {"ok": True}


@router.post("/events/{event_id}/activate")
async def activate_event(
    event_id: int, session: AsyncSession = Depends(get_session), _perm: None = _PERM
) -> dict[str, Any]:
    """Make this the running event, deactivating any other."""
    event = (
        await session.execute(select(FrenzyEvent).where(FrenzyEvent.id == event_id))
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "Event not found.")
    await session.execute(
        update(FrenzyEvent).where(FrenzyEvent.id != event_id).values(is_active=False)
    )
    event.is_active = True
    await session.commit()
    return {"ok": True, "active_event_id": event_id}


@router.post("/events/{event_id}/deactivate")
async def deactivate_event(
    event_id: int, session: AsyncSession = Depends(get_session), _perm: None = _PERM
) -> dict[str, Any]:
    """Stop the running event without deleting its progress."""
    event = (
        await session.execute(select(FrenzyEvent).where(FrenzyEvent.id == event_id))
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "Event not found.")
    event.is_active = False
    await session.commit()
    return {"ok": True}


@router.delete("/events/{event_id}")
async def delete_event(
    event_id: int, session: AsyncSession = Depends(get_session), _perm: None = _PERM
) -> dict[str, Any]:
    """Delete an event along with its teams and submissions."""
    event = (
        await session.execute(select(FrenzyEvent).where(FrenzyEvent.id == event_id))
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "Event not found.")
    await session.delete(event)
    await session.commit()
    return {"ok": True}

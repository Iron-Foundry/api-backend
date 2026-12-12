"""Staff route: create the frenzy event's WOM team competition and link it to the event."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx2
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzyTemplate
from app.dependencies import get_session
from app.services.http import WiseOldManHandler
from app.services.page_permissions import require_page_permission

from ._constants import (
    _WOM_API_KEY,
    _WOM_DISCORD_CONTACT,
    _WOM_GROUP_ID,
    _WOM_GROUP_KEY,
)
from ._wom_roster import desired_teams, load_roster
from ._wom_sync import needed_metrics

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))
# WOM refuses a start before its own clock; the margin covers the request's travel.
START_MARGIN = timedelta(minutes=1)


def competition_start(starts_at: datetime | None, now: datetime) -> datetime:
    """Now, or the event's start when that is later. WOM refuses a start in the past."""
    earliest = now + START_MARGIN
    return max(earliest, starts_at) if starts_at else earliest


def competition_payload(
    title: str,
    metrics: Sequence[str],
    teams: list[dict[str, Any]],
    starts_at: datetime,
    ends_at: datetime,
    group_key: str,
) -> dict[str, Any]:
    """The WOM create body: a team competition our group hosts."""
    return {
        "title": title,
        "metrics": list(metrics) or ["overall"],
        "startsAt": starts_at.isoformat(),
        "endsAt": ends_at.isoformat(),
        "groupId": int(_WOM_GROUP_ID),
        "groupVerificationCode": group_key,
        "teams": teams,
    }


async def _event(session: AsyncSession, event_id: int) -> FrenzyEvent:
    event = await session.get(FrenzyEvent, event_id)
    if event is None:
        raise HTTPException(404, "Event not found.")
    if event.wom_comp_id:
        raise HTTPException(409, "The event already has a WOM competition.")
    if not _WOM_GROUP_KEY:
        raise HTTPException(409, "WOM_GROUP_KEY is not set.")
    return event


@router.post("/events/{event_id}/wom-competition", status_code=201)
async def create_wom_competition(
    event_id: int,
    session: AsyncSession = Depends(get_session),
    _perm: None = _PERM,
) -> dict[str, Any]:
    """Create a WOM team competition for the event and link it.

    The title is the event's name, the teams and players are ours, and the metrics
    are those the card tracks (overall when none). It starts now, or at the event's
    start when that is later, and ends at the event's end. 409 when the event already
    has a competition, no group key is set or no team has players. 422 without an end
    in the future. 502 when WOM refuses.
    """
    event = await _event(session, event_id)
    now = datetime.now(UTC)
    starts_at = competition_start(event.starts_at, now)
    if event.ends_at is None or event.ends_at <= starts_at:
        raise HTTPException(422, "Set an end time after the start first.")
    template = await session.get(FrenzyTemplate, event.template_id)
    if template is None:
        raise HTTPException(409, "The event has no card.")
    teams = desired_teams(await load_roster(session, event_id), {})
    if not teams:
        raise HTTPException(409, "Draft the teams first.")

    metrics = sorted(needed_metrics(event, template))
    payload = competition_payload(
        event.name, metrics, teams, starts_at, event.ends_at, str(_WOM_GROUP_KEY)
    )
    async with WiseOldManHandler(
        api_key=_WOM_API_KEY, discord_contact=_WOM_DISCORD_CONTACT, timeout=15.0
    ) as wom:
        try:
            created = await wom.create_competition(payload)
        except httpx2.HTTPStatusError as exc:
            raise HTTPException(502, f"WOM refused: {exc.response.text}") from exc

    event.wom_comp_id = int(created["competition"]["id"])
    event.updated_at = now
    await session.commit()
    return {
        "wom_comp_id": event.wom_comp_id,
        "starts_at": payload["startsAt"],
        "ends_at": payload["endsAt"],
    }

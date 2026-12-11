"""The staff route that adds a frenzy submission for a card entry. It redraws standings."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam, FrenzyTemplate
from app.dependencies import get_current_user, get_session, get_valkey
from app.services.page_permissions import require_page_permission

from ._constants import _VALID_SOURCES, _VALID_SUBMISSION_TYPES
from ._progress import _recompute_team_progress
from ._submission_card import card_problem
from ._submission_effects import announce_new
from .schemas import SubmissionBody

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


async def _event_team(
    session: AsyncSession, event_id: int, team_id: int | None
) -> tuple[FrenzyEvent, FrenzyTeam]:
    event = await session.get(FrenzyEvent, event_id)
    if event is None:
        raise HTTPException(404, "Event not found.")
    if team_id is None:
        raise HTTPException(400, "payload must include team_id.")
    team = (
        await session.execute(
            select(FrenzyTeam).where(
                FrenzyTeam.id == team_id, FrenzyTeam.event_id == event_id
            )
        )
    ).scalar_one_or_none()
    if team is None:
        raise HTTPException(404, "Team not found in this event.")
    return event, team


async def _require_on_card(
    session: AsyncSession, event: FrenzyEvent, body: SubmissionBody
) -> None:
    template = await session.get(FrenzyTemplate, event.template_id)
    if template is None:
        raise HTTPException(404, "The event's template is gone.")
    problem = card_problem(template, body.submission_type, body.payload)
    if problem is not None:
        raise HTTPException(422, problem)


@router.post("/events/{event_id}/submissions", status_code=201)
async def create_submission(
    event_id: int,
    body: SubmissionBody,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Add a submission for an entry on the event's card, for review or approved."""
    if body.source not in _VALID_SOURCES:
        raise HTTPException(400, f"Invalid source. Must be one of: {_VALID_SOURCES}")
    if body.submission_type not in _VALID_SUBMISSION_TYPES:
        raise HTTPException(400, "Invalid submission_type.")
    event, team = await _event_team(session, event_id, body.payload.get("team_id"))
    await _require_on_card(session, event, body)

    auto_approve = body.source in (event.trusted_sources or [])
    now = datetime.now(UTC)
    sub = FrenzySubmission(
        event_id=event_id,
        team_id=team.id,
        discord_user_id=body.discord_user_id,
        player_rsn=body.player_rsn,
        source=body.source,
        submission_type=body.submission_type,
        payload={k: v for k, v in body.payload.items() if k != "team_id"},
        status="approved" if auto_approve else "pending",
        auto_approved=auto_approve,
        reviewed_by=int(current_user["sub"]) if auto_approve else None,
        reviewed_at=now if auto_approve else None,
        submitted_at=body.submitted_at or now,
        created_at=now,
    )
    session.add(sub)
    await session.flush()
    if auto_approve:
        await _recompute_team_progress(session, team)
    await session.commit()
    await announce_new(session, valkey, [sub], in_game=False)
    return {"id": sub.id, "status": sub.status, "auto_approved": sub.auto_approved}

"""Staff routes that add, review and delete frenzy submissions. Each redraws standings."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam
from app.dependencies import get_current_user, get_session, get_valkey
from app.services.page_permissions import require_page_permission

from ._constants import _VALID_SOURCES, _VALID_STATUSES, _VALID_SUBMISSION_TYPES
from ._discord_standings import publish_standings
from ._progress import _recompute_team_progress
from .schemas import SubmissionBody, SubmissionPatch

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


@router.post("/events/{event_id}/submissions", status_code=201)
async def create_submission(
    event_id: int,
    body: SubmissionBody,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Submit a completed task with its proof for review."""
    if body.source not in _VALID_SOURCES:
        raise HTTPException(400, f"Invalid source. Must be one of: {_VALID_SOURCES}")
    if body.submission_type not in _VALID_SUBMISSION_TYPES:
        raise HTTPException(400, "Invalid submission_type.")

    event = await session.get(FrenzyEvent, event_id)
    if event is None:
        raise HTTPException(404, "Event not found.")

    team_id: int | None = body.payload.get("team_id")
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

    trusted: list[str] = event.trusted_sources or []
    auto_approve = body.source in trusted
    now = datetime.now(UTC)
    submitted_at = body.submitted_at or now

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
        submitted_at=submitted_at,
        created_at=now,
    )
    session.add(sub)
    await session.flush()

    if auto_approve:
        await _recompute_team_progress(session, team)

    await session.commit()
    await publish_standings(session, valkey, event_id)
    return {"id": sub.id, "status": sub.status, "auto_approved": sub.auto_approved}


async def _submission_or_404(
    session: AsyncSession, event_id: int, submission_id: int
) -> FrenzySubmission:
    sub = await session.get(FrenzySubmission, submission_id)
    if sub is None or sub.event_id != event_id:
        raise HTTPException(404, "Submission not found.")
    return sub


async def _rescore(session: AsyncSession, team_id: int) -> None:
    team = await session.get(FrenzyTeam, team_id)
    if team is not None:
        await _recompute_team_progress(session, team)


@router.patch("/events/{event_id}/submissions/{submission_id}")
async def patch_submission(
    event_id: int,
    submission_id: int,
    body: SubmissionPatch,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
    current_user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """Approve, reject, or amend a submission. Rescores the team."""
    if body.status not in _VALID_STATUSES:
        raise HTTPException(400, f"Invalid status. Must be one of: {_VALID_STATUSES}")
    sub = await _submission_or_404(session, event_id, submission_id)
    prev_status = sub.status
    sub.status = body.status
    sub.review_notes = body.review_notes
    sub.reviewed_by = int(current_user["sub"])
    sub.reviewed_at = datetime.now(UTC)
    if body.status != prev_status and body.status in ("approved", "rejected"):
        await _rescore(session, sub.team_id)
    await session.commit()
    await publish_standings(session, valkey, event_id)
    return {"ok": True, "status": sub.status}


@router.delete("/events/{event_id}/submissions/{submission_id}")
async def delete_submission(
    event_id: int,
    submission_id: int,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> dict[str, Any]:
    """Delete a submission and remove its points from the team's score."""
    sub = await _submission_or_404(session, event_id, submission_id)
    was_approved = sub.status == "approved"
    team_id = sub.team_id
    await session.delete(sub)
    await session.flush()
    if was_approved:
        await _rescore(session, team_id)
    await session.commit()
    await publish_standings(session, valkey, event_id)
    return {"ok": True}

"""Staff routes that review and delete frenzy submissions. Each redraws standings."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam, FrenzyTemplate
from app.dependencies import get_current_user, get_session, get_valkey
from app.services.page_permissions import require_page_permission

from ._constants import _VALID_STATUSES
from ._discord_standings import publish_standings
from ._game_lines import broadcast_progress
from ._progress import _recompute_team_progress
from ._submission_card import card_problem
from ._submission_effects import announce_review
from .schemas import SubmissionPatch

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


async def _submission_or_404(
    session: AsyncSession, event_id: int, submission_id: int
) -> FrenzySubmission:
    sub = await session.get(FrenzySubmission, submission_id)
    if sub is None or sub.event_id != event_id:
        raise HTTPException(404, "Submission not found.")
    return sub


async def _moved_payload(
    session: AsyncSession, event_id: int, sub: FrenzySubmission, body: SubmissionPatch
) -> dict[str, Any] | None:
    entry = body.entry()
    if entry is None:
        return None
    if sub.submission_type != "item":
        raise HTTPException(422, "Only an item submission moves to a card item.")
    event = await session.get(FrenzyEvent, event_id)
    template = await session.get(FrenzyTemplate, event.template_id) if event else None
    payload = {**(sub.payload or {}), **entry}
    problem = (
        "The event has no card."
        if template is None
        else card_problem(template, "item", payload)
    )
    if problem is not None:
        raise HTTPException(422, problem)
    return payload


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
    """Approve, reject, or reopen a submission. A rejection needs a note.

    `tier`, `source_name` and `item_name` move an item submission to that card
    item, such as a ClanSocket drop the intake matched to the wrong card. 422 when
    the card has no such item. A status change or a move rescores the team. An
    approval is announced to the clan in game, a rejection goes to the player
    alone, and both post to the feed webhook.
    """
    if body.status not in _VALID_STATUSES:
        raise HTTPException(400, f"Invalid status. Must be one of: {_VALID_STATUSES}")
    note = (body.review_notes or "").strip() or None
    if body.status == "rejected" and note is None:
        raise HTTPException(422, "A rejection needs a note for the player.")
    sub = await _submission_or_404(session, event_id, submission_id)
    moved = await _moved_payload(session, event_id, sub, body)
    changed = body.status != sub.status
    if moved is not None:
        sub.payload = moved
    sub.status = body.status
    sub.review_notes = note
    sub.reviewed_by = int(current_user["sub"])
    sub.reviewed_at = datetime.now(UTC)
    if changed or moved is not None:
        await session.flush()
        await _rescore(session, sub.team_id)
    await session.commit()
    await announce_review(session, valkey, sub, decided=changed)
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
    await broadcast_progress(session, event_id)
    return {"ok": True}

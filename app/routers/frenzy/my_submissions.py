"""A signed-up player's own frenzy submissions: list, submit for their team, withdraw."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam, FrenzyTemplate
from app.dependencies import get_current_user, get_session, get_valkey

from ._discord_standings import publish_standings
from ._event_window import is_in_window
from ._my_submission_checks import own_proof_urls, placed_signup
from ._progress import _recompute_team_progress
from ._submission_card import card_problem
from ._submission_effects import announce_new
from .my_submission_schemas import MySubmissionBody, MySubmissionOut

router = APIRouter()
WEB_SOURCE = "web"


@router.get("/events/{event_id}/my-submissions", response_model=list[MySubmissionOut])
async def list_my_submissions(
    event_id: int,
    session: AsyncSession = Depends(get_session),
    user: dict[str, Any] = Depends(get_current_user),
) -> list[FrenzySubmission]:
    """The caller's own submissions for the event, newest first."""
    rows = await session.execute(
        select(FrenzySubmission)
        .where(
            FrenzySubmission.event_id == event_id,
            FrenzySubmission.discord_user_id == int(user["sub"]),
        )
        .order_by(FrenzySubmission.submitted_at.desc())
        .limit(200)
    )
    return list(rows.scalars())


@router.post(
    "/events/{event_id}/my-submissions", status_code=201, response_model=MySubmissionOut
)
async def create_my_submission(
    event_id: int,
    body: MySubmissionBody,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    user: dict[str, Any] = Depends(get_current_user),
) -> FrenzySubmission:
    """Submit a card entry for the caller's own team while the event runs.

    409 when the event is inactive or outside its start and end. The submission
    waits for review unless the event trusts `web`.
    """
    event = await session.get(FrenzyEvent, event_id)
    if event is None:
        raise HTTPException(404, "Event not found.")
    now = datetime.now(UTC)
    if not event.is_active or not is_in_window(event.starts_at, event.ends_at, now):
        raise HTTPException(409, "The event is not running.")
    signup = await placed_signup(session, event_id, user)
    template = await session.get(FrenzyTemplate, event.template_id)
    payload = body.payload()
    problem = (
        "The event has no card."
        if template is None
        else card_problem(template, body.submission_type, payload)
    )
    if problem is not None:
        raise HTTPException(422, problem)
    proofs = await own_proof_urls(session, body.proof_asset_ids, signup.discord_user_id)
    trusted = WEB_SOURCE in (event.trusted_sources or [])
    sub = FrenzySubmission(
        event_id=event_id,
        team_id=signup.team_id,
        discord_user_id=signup.discord_user_id,
        player_rsn=signup.rsn,
        source=WEB_SOURCE,
        submission_type=body.submission_type,
        payload=payload,
        proof_urls=proofs,
        status="approved" if trusted else "pending",
        auto_approved=trusted,
        reviewed_at=now if trusted else None,
        submitted_at=now,
        created_at=now,
    )
    session.add(sub)
    await session.flush()
    if trusted:
        team = await session.get(FrenzyTeam, signup.team_id)
        if team is not None:
            await _recompute_team_progress(session, team)
    await session.commit()
    await announce_new(session, valkey, [sub], in_game=True)
    return sub


@router.delete("/events/{event_id}/my-submissions/{submission_id}", status_code=204)
async def withdraw_my_submission(
    event_id: int,
    submission_id: int,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    user: dict[str, Any] = Depends(get_current_user),
) -> Response:
    """Withdraw one of the caller's own submissions while it waits for review."""
    sub = await session.get(FrenzySubmission, submission_id)
    if (
        sub is None
        or sub.event_id != event_id
        or sub.discord_user_id != int(user["sub"])
    ):
        raise HTTPException(404, "Submission not found.")
    if sub.status != "pending":
        raise HTTPException(
            409, "Only a submission that waits for review can be withdrawn."
        )
    await session.delete(sub)
    await session.commit()
    await publish_standings(session, valkey, event_id)
    return Response(status_code=204)

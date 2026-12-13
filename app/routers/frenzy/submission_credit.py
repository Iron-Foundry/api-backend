"""The staff route that moves the credit of a frenzy submission to a teammate."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzySignup, FrenzySubmission
from app.dependencies import get_session
from app.services.page_permissions import require_page_permission

from .schemas import SubmissionCredit

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


@router.put("/events/{event_id}/submissions/{submission_id}/credit")
async def put_submission_credit(
    event_id: int,
    submission_id: int,
    body: SubmissionCredit,
    session: AsyncSession = Depends(get_session),
    _perm: None = _PERM,
) -> dict[str, Any]:
    """Credit a submission to another signup on the submission's team.

    The submission takes the signup's Discord user and RSN. Its status, its card
    item and the team's points stay the same. 422 when the signup is on another
    team or in another event.
    """
    sub = await session.get(FrenzySubmission, submission_id)
    if sub is None or sub.event_id != event_id:
        raise HTTPException(404, "Submission not found.")
    signup = await session.get(FrenzySignup, body.signup_id)
    if signup is None or signup.event_id != event_id:
        raise HTTPException(422, "The signup is not in this event.")
    if signup.team_id != sub.team_id:
        raise HTTPException(422, "The signup is not on the submission's team.")
    sub.discord_user_id = signup.discord_user_id
    sub.player_rsn = signup.rsn
    await session.commit()
    return {"ok": True, "player_rsn": sub.player_rsn}

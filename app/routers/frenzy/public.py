"""The public view of the running frenzy event."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzyTemplate
from app.dependencies import get_optional_user, get_session

from ._standings import ranked_teams
from ._submission_stats import load_submission_stats
from .signup_schemas import MyFrenzySignup
from .signups import find_signup

router = APIRouter()


async def _my_signup(
    session: AsyncSession, event_id: int, viewer: dict[str, Any] | None
) -> dict[str, Any] | None:
    if viewer is None:
        return None
    signup = await find_signup(session, event_id, int(viewer["sub"]))
    if signup is None:
        return None
    return MyFrenzySignup.model_validate(signup, from_attributes=True).model_dump(
        mode="json"
    )


@router.get("/active")
async def get_active_event(
    session: AsyncSession = Depends(get_session),
    viewer: dict[str, Any] | None = Depends(get_optional_user),
) -> dict[str, Any]:
    """Return the active event with all teams ranked by total points.

    A signed-in caller also gets their own signup as `my_signup`. `submission_stats`
    holds the event's total, rejected, auto-accepted and staff-accepted submissions.
    """
    event = (
        await session.execute(
            select(FrenzyEvent).where(FrenzyEvent.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "No active frenzy event.")

    template = (
        await session.execute(
            select(FrenzyTemplate).where(FrenzyTemplate.id == event.template_id)
        )
    ).scalar_one_or_none()
    if template is None:
        raise HTTPException(500, "Event template not found.")

    teams_out = [
        {k: v for k, v in team.items() if k != "colour_index"}
        for team in await ranked_teams(session, event, template)
    ]
    return {
        "id": event.id,
        "name": event.name,
        "wom_comp_id": event.wom_comp_id,
        "starts_at": event.starts_at.isoformat() if event.starts_at else None,
        "ends_at": event.ends_at.isoformat() if event.ends_at else None,
        "template_id": event.template_id,
        "signups_open": event.signups_open,
        "my_signup": await _my_signup(session, event.id, viewer),
        "teams": teams_out,
        "submission_stats": await load_submission_stats(session, event.id),
    }

"""Staff access to a frenzy team's plan: read it and replace its priority list."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyTeam
from app.dependencies import get_current_user, get_session
from app.services.page_permissions import require_page_permission

from ._team_plan import read_plan, replace_priorities
from .team_plan_schemas import PrioritiesIn, TeamPlanOut

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


async def _team(session: AsyncSession, event_id: int, team_slug: str) -> FrenzyTeam:
    team = (
        await session.execute(
            select(FrenzyTeam).where(
                FrenzyTeam.event_id == event_id, FrenzyTeam.slug == team_slug
            )
        )
    ).scalar_one_or_none()
    if team is None:
        raise HTTPException(404, "Team not found.")
    return team


@router.get("/events/{event_id}/teams/{team_slug}/plan", response_model=TeamPlanOut)
async def get_team_plan(
    event_id: int,
    team_slug: str,
    session: AsyncSession = Depends(get_session),
    user: dict[str, Any] = Depends(get_current_user),
    _perm: None = _PERM,
) -> TeamPlanOut:
    """A team's priority list and its members' source flags."""
    team = await _team(session, event_id, team_slug)
    return await read_plan(session, team, int(user["sub"]), True)


@router.put(
    "/events/{event_id}/teams/{team_slug}/priorities", response_model=TeamPlanOut
)
async def put_team_priorities(
    event_id: int,
    team_slug: str,
    body: PrioritiesIn,
    session: AsyncSession = Depends(get_session),
    user: dict[str, Any] = Depends(get_current_user),
    _perm: None = _PERM,
) -> TeamPlanOut:
    """Replace a team's priority list. 422 when an entry is not on the card or repeats."""
    team = await _team(session, event_id, team_slug)
    user_id = int(user["sub"])
    await replace_priorities(session, team, body.entries, user_id, datetime.now(UTC))
    await session.commit()
    return await read_plan(session, team, user_id, True)

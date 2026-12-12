"""A team member's view of their frenzy team's plan: the priority list and source flags."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzySignup, FrenzyTeam
from app.dependencies import get_current_user, get_session

from ._my_submission_checks import placed_signup
from ._source_flags import add_flag, remove_flag
from ._team_plan import read_plan, replace_priorities
from .team_plan_schemas import PlanSource, PrioritiesIn, TeamPlanOut

router = APIRouter()
CAPTAIN = "captain"


async def _own_team(
    session: AsyncSession, event_id: int, user: dict[str, Any]
) -> tuple[FrenzySignup, FrenzyTeam]:
    signup = await placed_signup(session, event_id, user)
    team = await session.get(FrenzyTeam, signup.team_id)
    if team is None:
        raise HTTPException(409, "You are not on a team yet.")
    return signup, team


def _is_captain(signup: FrenzySignup) -> bool:
    return signup.pick_kind == CAPTAIN


@router.get("/events/{event_id}/my-team/plan", response_model=TeamPlanOut)
async def get_my_team_plan(
    event_id: int,
    session: AsyncSession = Depends(get_session),
    user: dict[str, Any] = Depends(get_current_user),
) -> TeamPlanOut:
    """The caller's team priority list and its members' source flags."""
    signup, team = await _own_team(session, event_id, user)
    return await read_plan(session, team, signup.discord_user_id, _is_captain(signup))


@router.put("/events/{event_id}/my-team/priorities", response_model=TeamPlanOut)
async def put_my_team_priorities(
    event_id: int,
    body: PrioritiesIn,
    session: AsyncSession = Depends(get_session),
    user: dict[str, Any] = Depends(get_current_user),
) -> TeamPlanOut:
    """Replace the team's priority list. Only the team captain can.

    403 for a member who is not the captain. 422 when an entry is not on the
    card or appears twice.
    """
    signup, team = await _own_team(session, event_id, user)
    if not _is_captain(signup):
        raise HTTPException(403, "Only the team captain can edit the priority list.")
    now = datetime.now(UTC)
    await replace_priorities(session, team, body.entries, signup.discord_user_id, now)
    await session.commit()
    return await read_plan(session, team, signup.discord_user_id, True)


@router.post("/events/{event_id}/my-team/source-flags", status_code=204)
async def flag_source(
    event_id: int,
    body: PlanSource,
    session: AsyncSession = Depends(get_session),
    user: dict[str, Any] = Depends(get_current_user),
) -> Response:
    """Flag a card source the caller needs items from. Only their team sees it."""
    signup, team = await _own_team(session, event_id, user)
    await add_flag(session, team, body, signup.discord_user_id, datetime.now(UTC))
    await session.commit()
    return Response(status_code=204)


@router.delete("/events/{event_id}/my-team/source-flags", status_code=204)
async def unflag_source(
    event_id: int,
    tier: str = Query(min_length=1, max_length=100),
    source_name: str = Query(min_length=1, max_length=200),
    session: AsyncSession = Depends(get_session),
    user: dict[str, Any] = Depends(get_current_user),
) -> Response:
    """Remove the caller's flag on a card source. 404 when they have none on it."""
    signup, team = await _own_team(session, event_id, user)
    source = PlanSource(tier=tier, source_name=source_name)
    await remove_flag(session, team, source, signup.discord_user_id)
    await session.commit()
    return Response(status_code=204)

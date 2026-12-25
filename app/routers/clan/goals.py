from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import Row, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import MemberGoals, PlayerSnapshot, UserAccount
from app.dependencies import get_session
from app.services.member_goals import GoalOut, public_goals, with_tracked_numbers

from ._helpers import _enrich_with_ranks

router = APIRouter()


class PlayerGoals(BaseModel):
    rsn: str
    clan_rank: str | None
    discord_rank: str | None
    goals: list[GoalOut]
    updated_at: datetime | None


class ClanGoalsPage(BaseModel):
    players: list[PlayerGoals]
    total: int


def _current_goals(row: Row[Any], year: int) -> list[GoalOut]:
    snapshot = {
        "skills": row.skills or {},
        "bosses": row.bosses or {},
        "activities": row.activities or {},
    }
    return public_goals(row.rsn, with_tracked_numbers(row.goals or [], snapshot, year))


@router.get("/goals", response_model=ClanGoalsPage, response_model_exclude_unset=True)
async def clan_goals(
    limit: int = Query(default=200, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> ClanGoalsPage:
    """Return all linked accounts by name, each with its goals of all years. Public.

    An account without goals has an empty list. The numbers that Wise Old Man
    tracks come from the newest snapshot, and a past year keeps its last numbers.
    """
    total = await session.scalar(select(func.count()).select_from(UserAccount))
    name = func.lower(UserAccount.rsn)
    rows = await session.execute(
        select(
            UserAccount.rsn,
            MemberGoals.goals,
            MemberGoals.updated_at,
            PlayerSnapshot.skills,
            PlayerSnapshot.bosses,
            PlayerSnapshot.activities,
        )
        .outerjoin(
            MemberGoals,
            (MemberGoals.discord_user_id == UserAccount.discord_user_id)
            & (func.lower(MemberGoals.rsn) == name),
        )
        .outerjoin(PlayerSnapshot, func.lower(PlayerSnapshot.rsn) == name)
        .order_by(name)
        .limit(limit)
        .offset(offset)
    )
    year = datetime.now(UTC).year
    players: list[dict[str, Any]] = [
        {
            "rsn": row.rsn,
            "clan_rank": None,
            "discord_rank": None,
            "goals": _current_goals(row, year),
            "updated_at": row.updated_at,
        }
        for row in rows
    ]
    await _enrich_with_ranks({p["rsn"].lower(): [p] for p in players}, session)
    return ClanGoalsPage(
        players=[PlayerGoals.model_validate(p) for p in players], total=total or 0
    )

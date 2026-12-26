from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import MemberGoals, UserAccount
from app.dependencies import get_current_user, get_session
from app.services.goal_starts import with_starts
from app.services.member_goals import StoredGoal

router = APIRouter()


class GoalsSaveRequest(BaseModel):
    goals: list[StoredGoal] = Field(max_length=500)
    carried_year: int | None = Field(default=None, ge=2020, le=2100)


@router.get("/goals/{token}")
async def get_goals_by_token(
    token: uuid.UUID,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Return stored goals for a share token (public)."""
    result = await session.execute(
        select(MemberGoals.rsn, MemberGoals.goals, MemberGoals.updated_at).where(
            MemberGoals.share_token == token
        )
    )
    row = result.one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Goals not found")
    return {
        "rsn": row.rsn,
        "goals": row.goals or [],
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.get("/me/goals/{rsn}")
async def get_my_goals(
    rsn: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Return the authenticated user's goals and share token for a linked RSN."""
    discord_user_id = int(current_user["sub"])
    result = await session.execute(
        select(
            MemberGoals.goals,
            MemberGoals.share_token,
            MemberGoals.carried_year,
            MemberGoals.updated_at,
        ).where(
            MemberGoals.discord_user_id == discord_user_id,
            func.lower(MemberGoals.rsn) == rsn.lower(),
        )
    )
    row = result.one_or_none()
    if not row:
        return {
            "rsn": rsn,
            "goals": [],
            "share_token": None,
            "carried_year": None,
            "updated_at": None,
        }
    return {
        "rsn": rsn,
        "goals": row.goals or [],
        "share_token": str(row.share_token),
        "carried_year": row.carried_year,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


@router.put("/me/goals/{rsn}")
async def save_my_goals(
    rsn: str,
    body: GoalsSaveRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Upsert the authenticated user's goals for a linked RSN.

    `carried_year` is the value the list was read with. A list read before New Year
    and saved after it then gets its unfinished goals again on the next hourly run.
    The server sets `started_on` and `carried_from`, and ignores the sent values.
    """
    discord_user_id = int(current_user["sub"])

    owned = await session.execute(
        select(UserAccount.rsn).where(
            UserAccount.discord_user_id == discord_user_id,
            func.lower(UserAccount.rsn) == rsn.lower(),
        )
    )
    if not owned.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="RSN not linked to your account")

    stored = await session.scalar(
        select(MemberGoals.goals)
        .where(
            MemberGoals.discord_user_id == discord_user_id,
            MemberGoals.rsn == rsn.lower(),
        )
        .with_for_update()
    )
    now = datetime.now(UTC)
    goals = [
        g.model_dump(mode="json", by_alias=True, exclude_unset=True) for g in body.goals
    ]
    changes: dict[str, Any] = {
        "goals": with_starts(goals, stored or [], now.date()),
        "updated_at": now,
    }
    if body.carried_year is not None:
        changes["carried_year"] = min(body.carried_year, now.year)
    stmt = pg_insert(MemberGoals).values(
        discord_user_id=discord_user_id, rsn=rsn.lower(), **changes
    )
    await session.execute(
        stmt.on_conflict_do_update(constraint="uq_member_goals_user_rsn", set_=changes)
    )
    await session.commit()

    token_result = await session.execute(
        select(MemberGoals.share_token).where(
            MemberGoals.discord_user_id == discord_user_id,
            func.lower(MemberGoals.rsn) == rsn.lower(),
        )
    )
    share_token = str(token_result.scalar_one())
    return {"rsn": rsn, "share_token": share_token, "updated_at": now.isoformat()}

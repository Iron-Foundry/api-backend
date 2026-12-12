"""A team member's flags on the card sources they need items from: add and remove."""

from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzySourceFlag, FrenzyTeam

from ._team_plan import check_on_card
from .team_plan_schemas import PlanSource, PriorityEntry


async def add_flag(
    session: AsyncSession,
    team: FrenzyTeam,
    source: PlanSource,
    user_id: int,
    now: datetime,
) -> None:
    """Flag a card source for the member; a second flag on it changes nothing."""
    await check_on_card(session, team, [PriorityEntry(**source.model_dump())])
    await session.execute(
        insert(FrenzySourceFlag)
        .values(
            team_id=team.id,
            discord_user_id=user_id,
            tier=source.tier,
            source_name=source.source_name,
            flagged_at=now,
        )
        .on_conflict_do_nothing()
    )


async def remove_flag(
    session: AsyncSession, team: FrenzyTeam, source: PlanSource, user_id: int
) -> None:
    """Remove the member's flag on a card source; 404 when they have none on it."""
    removed = await session.execute(
        delete(FrenzySourceFlag)
        .where(
            FrenzySourceFlag.team_id == team.id,
            FrenzySourceFlag.discord_user_id == user_id,
            FrenzySourceFlag.tier == source.tier,
            FrenzySourceFlag.source_name == source.source_name,
        )
        .returning(FrenzySourceFlag.team_id)
    )
    if removed.first() is None:
        raise HTTPException(404, "You have no flag on that source.")

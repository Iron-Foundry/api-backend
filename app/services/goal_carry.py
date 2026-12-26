"""The unfinished goals of a year, copied into the next year with their progress."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import MemberGoals

type SavedGoal = dict[str, Any]


def is_complete(goal: SavedGoal) -> bool:
    if goal.get("type") == "checkbox":
        return bool(goal.get("checked"))
    target = goal.get("target") or 0
    return target > 0 and (goal.get("current") or 0) >= target


def _title(goal: SavedGoal) -> str:
    return str(goal.get("title", "")).strip().casefold()


def _metric(goal: SavedGoal) -> tuple[Any, Any] | None:
    metric = goal.get("wmMetric")
    return (goal.get("wmMetricType"), metric) if metric else None


def with_carried_goals(goals: list[SavedGoal], year: int) -> list[SavedGoal]:
    """The goals, with a copy in `year` of each unfinished one of the year before.

    The year before keeps its own goals. A goal the member already planned for
    `year`, by its title or its tracked metric, stays as planned. `carried_from`
    keeps the first year of a goal that is carried more than once.
    """
    planned = [goal for goal in goals if goal.get("year") == year]
    titles = {_title(goal) for goal in planned}
    metrics = {_metric(goal) for goal in planned} - {None}
    carried = [
        {
            **goal,
            "id": str(uuid.uuid4()),
            "year": year,
            "carried_from": goal.get("carried_from") or year - 1,
        }
        for goal in goals
        if goal.get("year") == year - 1
        and not is_complete(goal)
        and _title(goal) not in titles
        and _metric(goal) not in metrics
    ]
    return [*goals, *carried]


async def store_carried_goals(session: AsyncSession, now: datetime) -> int:
    """Carry the goals of each account that has not had its turn. Does not commit.

    `carried_year` allows one turn a year, so a carried goal the member removes
    does not come back.
    """
    rows = await session.scalars(
        select(MemberGoals)
        .where(MemberGoals.carried_year < now.year)
        .with_for_update(of=MemberGoals)
    )
    changed = 0
    for saved in rows:
        goals = with_carried_goals(saved.goals, now.year)
        changed += len(goals) > len(saved.goals)
        saved.goals = goals
        saved.carried_year = now.year
    await session.flush()
    return changed


async def update_carried_goals(
    session_factory: async_sessionmaker[AsyncSession], now: datetime
) -> None:
    """Carry the goals after a ranking run, whose own result never waits on it."""
    try:
        async with session_factory() as session:
            changed = await store_carried_goals(session, now)
            await session.commit()
    except Exception:
        logger.exception("goals: the unfinished goals did not carry over")
        return
    if changed:
        logger.info("goals: carried goals of {} accounts to {}", changed, now.year)

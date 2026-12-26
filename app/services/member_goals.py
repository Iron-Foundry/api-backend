"""The goals of the clan's accounts, with the tracked numbers of Wise Old Man."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from typing import Any, Literal

from loguru import logger
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import MemberGoals, PlayerSnapshot

type SnapshotKind = Literal["skill_xp", "boss_kc", "activity"]
type SnapshotValues = Mapping[str, Mapping[str, Any]]

_SNAPSHOT_PART: dict[str, str] = {
    "skill_xp": "skills",
    "boss_kc": "bosses",
    "activity": "activities",
}


class GoalOut(BaseModel):
    """One goal as the public lists show it."""

    model_config = ConfigDict(allow_inf_nan=False)

    id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=200)
    category: Literal["osrs", "clan", "custom"]
    type: Literal["progress", "checkbox"] | None = None
    checked: bool | None = None
    current: float
    target: float
    unit: str = Field(max_length=40)
    year: int = Field(ge=2020, le=2100)
    started_on: date | None = Field(
        default=None,
        description="The day the member added the goal. Null when it is not known.",
    )
    carried_from: int | None = Field(
        default=None,
        description="The first year of a goal carried over from an earlier year.",
    )


class StoredGoal(GoalOut):
    """One goal as the member saves it, with the WOM metric that moves it."""

    metric_type: SnapshotKind | None = Field(default=None, alias="wmMetricType")
    metric: str | None = Field(default=None, alias="wmMetric", max_length=80)


def with_tracked_numbers(
    goals: list[dict[str, Any]], snapshot: SnapshotValues, year: int
) -> list[dict[str, Any]]:
    """The goals with each WOM-tracked number read from the snapshot.

    A goal of a year before `year` keeps the number it ended on. Wise Old Man
    answers -1 for an unranked metric, and such a goal stands at 0.
    """
    return [_tracked(goal, snapshot, year) for goal in goals]


def _tracked(
    goal: dict[str, Any], snapshot: SnapshotValues, year: int
) -> dict[str, Any]:
    part = _SNAPSHOT_PART.get(str(goal.get("wmMetricType")))
    goal_year = goal.get("year")
    if part is None or not isinstance(goal_year, int) or goal_year < year:
        return goal
    value = snapshot.get(part, {}).get(str(goal.get("wmMetric")))
    return goal if value is None else {**goal, "current": max(0, round(value))}


def public_goals(rsn: str, goals: list[dict[str, Any]]) -> list[GoalOut]:
    """The goals a public list can show. A malformed one is logged and left out."""
    shown: list[GoalOut] = []
    for goal in goals:
        try:
            shown.append(GoalOut.model_validate(goal))
        except ValidationError as exc:
            logger.warning("goals: a goal of {} is malformed: {}", rsn, exc)
    return shown


async def store_tracked_numbers(session: AsyncSession, now: datetime) -> int:
    """Write the current WOM numbers into the saved goals. Does not commit.

    A year ends on the last numbers written here, because a later run leaves the
    goals of a past year alone. The time of the member's own change stays.
    """
    rows = await session.execute(
        select(MemberGoals, PlayerSnapshot)
        .join(
            PlayerSnapshot,
            func.lower(PlayerSnapshot.rsn) == func.lower(MemberGoals.rsn),
        )
        .with_for_update(of=MemberGoals)
    )
    changed = 0
    for saved, snapshot in rows.tuples():
        values = {
            "skills": snapshot.skills,
            "bosses": snapshot.bosses,
            "activities": snapshot.activities,
        }
        goals = with_tracked_numbers(saved.goals, values, now.year)
        if goals != saved.goals:
            saved.goals = goals
            changed += 1
    await session.flush()
    return changed


async def update_tracked_goals(
    session_factory: async_sessionmaker[AsyncSession], now: datetime
) -> None:
    """Store the tracked numbers after a ranking run, whose own result never waits on it."""
    try:
        async with session_factory() as session:
            changed = await store_tracked_numbers(session, now)
            await session.commit()
    except Exception:
        logger.exception("goals: the tracked numbers did not update")
        return
    logger.info("goals: moved the tracked numbers of {} accounts", changed)

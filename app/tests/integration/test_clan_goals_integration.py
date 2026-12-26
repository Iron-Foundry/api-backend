"""The public goal lists, and the hourly write of the tracked numbers."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import MemberGoals, PlayerSnapshot, User, UserAccount
from app.services.goal_carry import store_carried_goals
from app.services.member_goals import store_tracked_numbers

pytestmark = pytest.mark.integration

OWNER = 701_159_674_829_078_559
CHANGED_AT = datetime(2026, 3, 1, tzinfo=UTC)
YEAR = datetime.now(UTC).year


def _goal(year: int) -> dict[str, Any]:
    return {
        "id": f"zulrah-{year}",
        "title": "Zulrah",
        "category": "osrs",
        "current": 5,
        "target": 2000,
        "unit": "kc",
        "year": year,
        "wmMetricType": "boss_kc",
        "wmMetric": "zulrah",
    }


async def _seed(engine: AsyncEngine) -> None:
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session:
        session.add(
            User(
                discord_user_id=OWNER,
                discord_username="ada",
                clan_rank="ruby",
                stats_opt_out=True,
                created_at=now,
                updated_at=now,
            )
        )
        await session.flush()
        for rsn in ("Iron Ada", "Zed Ada"):
            session.add(UserAccount(discord_user_id=OWNER, rsn=rsn, created_at=now))
        session.add(
            MemberGoals(
                discord_user_id=OWNER,
                rsn="iron ada",
                goals=[_goal(YEAR - 1), _goal(YEAR)],
                updated_at=CHANGED_AT,
            )
        )
        session.add(
            PlayerSnapshot(
                rsn="iron ada",
                skills={},
                bosses={"zulrah": 1204},
                activities={},
                fetched_at=now,
            )
        )
        await session.commit()


async def test_goals_show_an_opted_out_member(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await _seed(seed_engine)

    body = (await anon_client.get("/clan/goals")).json()

    ada, zed = body["players"]
    assert (ada["rsn"], ada["clan_rank"], body["total"]) == ("Iron Ada", "ruby", 2)
    assert [(g["year"], g["current"]) for g in ada["goals"]] == [
        (YEAR - 1, 5),
        (YEAR, 1204),
    ]
    assert "wmMetric" not in ada["goals"][0]
    assert (zed["rsn"], zed["goals"], zed["updated_at"]) == ("Zed Ada", [], None)


async def test_goals_page_by_name(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await _seed(seed_engine)

    page = await anon_client.get("/clan/goals", params={"limit": 1, "offset": 1})

    assert [p["rsn"] for p in page.json()["players"]] == ["Zed Ada"]
    assert page.json()["total"] == 2


async def _carry(engine: AsyncEngine) -> int:
    async with AsyncSession(engine) as session:
        new_year = datetime(YEAR + 1, 1, 1, tzinfo=UTC)
        changed = await store_carried_goals(session, new_year)
        await session.commit()
    return changed


async def _set_goals(
    engine: AsyncEngine, goals: list[dict[str, Any]], carried_year: int
) -> None:
    async with AsyncSession(engine) as session:
        saved = (await session.scalars(select(MemberGoals))).one()
        saved.goals, saved.carried_year = goals, carried_year
        await session.commit()


async def test_removed_carried_goal_stays_removed(
    client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await _seed(seed_engine)
    await _set_goals(seed_engine, [_goal(YEAR)], YEAR)

    assert await _carry(seed_engine) == 1
    async with AsyncSession(seed_engine) as session:
        saved = (await session.scalars(select(MemberGoals))).one()
    numbers = [(goal["year"], goal["current"]) for goal in saved.goals]
    assert numbers == [(YEAR, 5), (YEAR + 1, 5)]
    assert (saved.carried_year, saved.updated_at) == (YEAR + 1, CHANGED_AT)

    await _set_goals(seed_engine, [_goal(YEAR)], YEAR + 1)
    assert await _carry(seed_engine) == 0


async def test_run_stores_this_years_numbers(
    client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await _seed(seed_engine)

    async with AsyncSession(seed_engine) as session:
        changed = await store_tracked_numbers(session, datetime.now(UTC))
        await session.commit()

    async with AsyncSession(seed_engine) as session:
        saved = (await session.scalars(select(MemberGoals))).one()
    assert changed == 1
    assert [goal["current"] for goal in saved.goals] == [5, 1204]
    assert saved.updated_at == CHANGED_AT

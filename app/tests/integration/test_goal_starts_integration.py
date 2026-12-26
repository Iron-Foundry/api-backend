"""The start of a goal, from the member's save to the public list."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import MemberGoals, User, UserAccount
from app.tests.conftest import TEST_USER

pytestmark = pytest.mark.integration

NOW = datetime.now(UTC)


def _goal(goal_id: str, **changes: Any) -> dict[str, Any]:
    return {
        "id": goal_id,
        "title": goal_id,
        "category": "custom",
        "current": 1,
        "target": 10,
        "unit": "",
        "year": NOW.year,
        **changes,
    }


async def _seed(engine: AsyncEngine, goals: list[dict[str, Any]]) -> None:
    owner = int(TEST_USER["sub"])
    async with AsyncSession(engine) as session:
        session.add(
            User(
                discord_user_id=owner,
                discord_username="ada",
                created_at=NOW,
                updated_at=NOW,
            )
        )
        await session.flush()
        session.add(UserAccount(discord_user_id=owner, rsn="Ada", created_at=NOW))
        session.add(
            MemberGoals(discord_user_id=owner, rsn="ada", goals=goals, updated_at=NOW)
        )
        await session.commit()


async def test_edited_goal_keeps_its_start(
    client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    carried = {"started_on": "2025-03-09", "carried_from": 2025}
    await _seed(seed_engine, [_goal("old", **carried), _goal("undated")])

    sent = [_goal("old", current=4), _goal("undated"), _goal("new")]
    saved = await client.put("/members/me/goals/Ada", json={"goals": sent})
    assert saved.status_code == 200

    [ada] = (await client.get("/clan/goals")).json()["players"]
    starts = [(g.get("started_on"), g.get("carried_from")) for g in ada["goals"]]
    assert ada["goals"][0]["current"] == 4
    assert starts == [
        ("2025-03-09", 2025),
        (None, None),
        (datetime.now(UTC).date().isoformat(), None),
    ]

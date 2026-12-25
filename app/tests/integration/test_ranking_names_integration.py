"""A player has one ranking and one snapshot, whatever the case of their name."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import PlayerRanking, PlayerSnapshot, User, UserAccount
from app.services.ranking_service._store import store_ranking_run
from app.services.rsn_cascade import cascade_rsn_change

pytestmark = pytest.mark.integration

OWNER = 701_159_674_829_078_559


async def _seed_member(engine: AsyncEngine, rsn: str) -> None:
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session:
        session.add(
            User(
                discord_user_id=OWNER,
                discord_username="ada",
                rsn=rsn,
                created_at=now,
                updated_at=now,
            )
        )
        await session.flush()
        session.add(UserAccount(discord_user_id=OWNER, rsn=rsn, created_at=now))
        await session.commit()


async def _run(engine: AsyncEngine, rsn: str, points: int) -> None:
    now = datetime.now(UTC)
    values: dict[str, Any] = {"skills": {}, "bosses": {}, "activities": {}}
    snapshot = {"rsn": rsn, **values, "ehp": None, "ehb": None, "fetched_at": now}
    ranking = {"rsn": rsn, "rank": "Rank 1", "points": points}
    async with AsyncSession(engine) as session:
        await store_ranking_run(
            session, [snapshot], [{**ranking, "boss_points": 0, "skill_points": 0}], now
        )
        await session.commit()


async def test_renamed_player_keeps_one_row(
    client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await _seed_member(seed_engine, "Old Ada")
    await _run(seed_engine, "old ada", 10)
    async with AsyncSession(seed_engine) as session:
        await cascade_rsn_change(session, "Old Ada", "Ada_B")
    await _run(seed_engine, "ada_b", 25)

    for path in ("", "/profile", "/breakdown"):
        response = await client.get(f"/ranking/player/ADA_b{path}")
        assert response.status_code == 200, path
    profile = (await client.get("/ranking/player/ada_b/profile")).json()
    assert [(a["rsn"], a["points"]) for a in profile["accounts"]] == [("Ada_B", 25)]
    async with AsyncSession(seed_engine) as session:
        names = (await session.scalars(select(PlayerSnapshot.rsn))).all()
        owners = (await session.scalars(select(PlayerRanking.discord_user_id))).all()
    assert (names, owners) == (["Ada_B"], [OWNER])


async def test_rename_keeps_the_newer_row(
    client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await _seed_member(seed_engine, "Old Ada")
    await _run(seed_engine, "old ada", 10)
    await _run(seed_engine, "ada", 25)

    async with AsyncSession(seed_engine) as session:
        await cascade_rsn_change(session, "Old Ada", "Ada")

    results = (await client.get("/ranking/results")).json()
    assert [(p["rsn"], p["points"]) for p in results["players"]] == [("Ada", 25)]


async def test_underscore_matches_only_itself(
    client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await _run(seed_engine, "ada_b", 10)
    await _run(seed_engine, "adaxb", 25)

    assert (await client.get("/ranking/player/ada_b")).json()["points"] == 10

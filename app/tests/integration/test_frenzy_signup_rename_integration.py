"""A renamed player keeps their frenzy signup, against the real database."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import ClansocketAccount, FrenzySignup, FrenzyTeam
from app.services.rsn_cascade import cascade_rsn_change
from app.tests._clansocket_shapes import (
    ACCOUNT_HASH,
    loot_frame,
    member,
    signed_request,
)
from app.tests.integration._frenzy_clansocket_seed import DROP, URL, seed_team
from app.tests.integration._frenzy_signup_seed import add_member

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("_truncate")]

NEW_RSN = "Ada Reborn"


async def _seed_known_hash(engine: AsyncEngine) -> None:
    async with AsyncSession(engine) as session:
        session.add(
            ClansocketAccount(
                account_hash=ACCOUNT_HASH, rsn="Iron Ada", seen_at=datetime.now(UTC)
            )
        )
        await session.commit()


async def _roster(engine: AsyncEngine, team_id: int) -> tuple[str, list[str]]:
    async with AsyncSession(engine) as session:
        signup = (await session.execute(select(FrenzySignup))).scalar_one()
        team = await session.get(FrenzyTeam, team_id)
        assert team is not None
        return signup.rsn, list(team.participants or [])


async def test_new_name_on_drop_keeps_signup(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    _, team_id = await seed_team(seed_engine, ["clansocket"])
    await _seed_known_hash(seed_engine)
    renamed = loot_frame(DROP["data"]["source"], [(21907, "Vorkath's head", 1)])
    renamed["member"] = member(NEW_RSN)
    body, headers = signed_request([renamed], "d-renamed")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.json() == {"duplicate": False, "submissions": 1}, resp.text
    assert await _roster(seed_engine, team_id) == (NEW_RSN, [NEW_RSN])


async def test_wom_rename_moves_signup(seed_engine: AsyncEngine) -> None:
    _, team_id = await seed_team(seed_engine, ["clansocket"])
    await add_member(seed_engine, 900_001, ["Iron Ada"])

    async with AsyncSession(seed_engine) as session:
        await cascade_rsn_change(session, "Iron Ada", NEW_RSN)

    assert await _roster(seed_engine, team_id) == (NEW_RSN, [NEW_RSN])

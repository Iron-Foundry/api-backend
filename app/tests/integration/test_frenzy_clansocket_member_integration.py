"""A frame's `member` names its account, against the real database."""

from __future__ import annotations

from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import ClansocketHeldLoot
from app.tests._clansocket_shapes import loot_frame, member, signed_request
from app.tests.integration._frenzy_clansocket_seed import URL, seed_team

pytestmark = pytest.mark.integration

ITEMS = [(21907, "Vorkath's head", 1)]


@pytest.mark.parametrize(
    ("named", "submissions", "held"),
    [(member("Iron Ada"), 1, 0), (None, 0, 1)],
)
async def test_member_names_the_drop(
    anon_client: AsyncClient,
    seed_engine: AsyncEngine,
    named: dict[str, Any] | None,
    submissions: int,
    held: int,
) -> None:
    await seed_team(seed_engine, ["clansocket"])
    body, headers = signed_request([loot_frame("Vorkath", ITEMS, named)], "d-m")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.json() == {"duplicate": False, "submissions": submissions}, resp.text
    async with AsyncSession(seed_engine) as session:
        count = await session.execute(select(func.count(ClansocketHeldLoot.id)))
        assert count.scalar_one() == held

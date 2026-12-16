"""A frame's `member` or the clan's proven members name its account, on the real database."""

from __future__ import annotations

from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import ClansocketHeldLoot
from app.tests._clansocket_shapes import (
    ACCOUNT_HASH,
    loot_frame,
    member,
    signed_request,
)
from app.tests.integration._frenzy_clansocket_seed import URL, seed_team
from app.tests.integration._osrsclans_broadcast_capture import capture_broadcasts

pytestmark = pytest.mark.integration

ITEMS = [(21907, "Vorkath's head", 1)]


async def _held(engine: AsyncEngine) -> int:
    async with AsyncSession(engine) as session:
        count = await session.execute(select(func.count(ClansocketHeldLoot.id)))
        return count.scalar_one()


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

    assert resp.json() == {
        "duplicate": False,
        "submissions": submissions,
        "chat_lines": 0,
    }, resp.text
    assert await _held(seed_engine) == held


@pytest.mark.parametrize(
    ("proven", "submissions", "held"),
    [({ACCOUNT_HASH: "Iron Ada"}, 1, 0), ({"another-hash": "Iron Ada"}, 0, 1)],
)
async def test_proven_member_names_unnamed_drop(
    anon_client: AsyncClient,
    seed_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
    proven: dict[str, str],
    submissions: int,
    held: int,
) -> None:
    capture_broadcasts(monkeypatch, proven)
    await seed_team(seed_engine, ["clansocket"])
    body, headers = signed_request([loot_frame("Vorkath", ITEMS)], "d-p")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.json() == {
        "duplicate": False,
        "submissions": submissions,
        "chat_lines": 0,
    }, resp.text
    assert await _held(seed_engine) == held

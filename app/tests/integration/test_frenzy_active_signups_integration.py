"""The public list of the active frenzy event's signups, against the real database."""

from __future__ import annotations

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.tests.integration._frenzy_draft_seed import POOL, seed_event

pytestmark = pytest.mark.integration


async def test_signups_carry_ingame_rank_strongest_first(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await seed_event(seed_engine)

    resp = await anon_client.get("/frenzy/active/signups")

    assert resp.status_code == 200, resp.text
    members = resp.json()["members"]
    assert [m["rsn"] for m in members] == [*POOL, "Cap A", "Cap B"]
    first = members[0]
    assert (first["clan_rank"], first["points"], first["timezone"]) == (
        "sapphire",
        600,
        "Asia/Kolkata",
    )
    assert (members[1]["clan_rank"], members[-1]["points"]) == (None, None)


async def test_signups_need_an_active_event(anon_client: AsyncClient) -> None:
    assert (await anon_client.get("/frenzy/active/signups")).status_code == 404

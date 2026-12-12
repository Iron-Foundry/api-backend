"""A frenzy team's priority list and source flags, against the real database."""

from __future__ import annotations

from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzySignup
from app.tests.conftest import TEST_USER
from app.tests.integration._frenzy_clansocket_seed import seed_team

pytestmark = pytest.mark.integration

PLAYER = int(TEST_USER["sub"])
ZULRAH = {"tier": "Tier 1", "source_name": "Zulrah", "item_name": None}
HEAD = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Vorkath's head"}
VORKATH = {"tier": "Tier 1", "source_name": "Vorkath"}


async def _seed(engine: AsyncEngine, pick_kind: str | None) -> int:
    event_id, _ = await seed_team(engine, [], PLAYER)
    async with AsyncSession(engine) as session:
        await session.execute(
            update(FrenzySignup)
            .where(FrenzySignup.event_id == event_id)
            .values(pick_kind=pick_kind)
        )
        await session.commit()
    return event_id


@pytest.mark.parametrize(("pick_kind", "status"), [("captain", 200), (None, 403)])
async def test_only_captain_edits_priorities(
    client: AsyncClient, seed_engine: AsyncEngine, pick_kind: str | None, status: int
) -> None:
    event_id = await _seed(seed_engine, pick_kind)
    base = f"/frenzy/events/{event_id}/my-team"

    resp = await client.put(f"{base}/priorities", json={"entries": [ZULRAH, HEAD]})

    assert resp.status_code == status, resp.text
    plan = (await client.get(f"{base}/plan")).json()
    assert plan["priorities"] == ([ZULRAH, HEAD] if status == 200 else [])
    assert plan["can_edit_priorities"] is (status == 200)


@pytest.mark.parametrize(
    "entries",
    [
        [{"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Draconic visage"}],
        [{"tier": "Tier 9", "source_name": "Vorkath"}],
        [HEAD, HEAD],
    ],
    ids=["item-off-card", "tier-off-card", "repeated"],
)
async def test_bad_priority_list_is_refused(
    client: AsyncClient, seed_engine: AsyncEngine, entries: list[dict[str, Any]]
) -> None:
    event_id = await _seed(seed_engine, "captain")

    resp = await client.put(
        f"/frenzy/events/{event_id}/my-team/priorities", json={"entries": entries}
    )

    assert resp.status_code == 422, resp.text


async def test_staff_edits_any_team_priorities(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id = await _seed(seed_engine, None)
    url = f"/frenzy/events/{event_id}/teams/anvil/priorities"

    resp = await staff_client.put(url, json={"entries": [HEAD]})

    assert resp.status_code == 200, resp.text
    assert resp.json()["priorities"] == [HEAD]


async def test_member_flags_and_unflags_a_source(
    client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id = await _seed(seed_engine, None)
    base = f"/frenzy/events/{event_id}/my-team"

    assert (await client.post(f"{base}/source-flags", json=VORKATH)).status_code == 204
    flags = (await client.get(f"{base}/plan")).json()["flags"]
    assert [(f["source_name"], f["rsn"], f["is_mine"]) for f in flags] == [
        ("Vorkath", "Iron Ada", True)
    ]

    removed = await client.delete(f"{base}/source-flags", params=VORKATH)
    again = await client.delete(f"{base}/source-flags", params=VORKATH)

    assert (removed.status_code, again.status_code) == (204, 404)
    assert (await client.get(f"{base}/plan")).json()["flags"] == []

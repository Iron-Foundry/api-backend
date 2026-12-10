"""Frenzy draft edges against the real database: races and thin rosters."""

from __future__ import annotations

import asyncio

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.tests.integration._frenzy_draft_seed import POOL, rosters, seed_event
from app.tests.integration._frenzy_signup_seed import draw

pytestmark = pytest.mark.integration


async def test_simultaneous_picks_take_one_turn(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, ids = await seed_event(seed_engine)
    draft = await draw(staff_client, event_id, ids)
    assert (await staff_client.post(f"{draft}/start")).status_code == 200

    first, second = await asyncio.gather(
        *(
            staff_client.post(
                f"{draft}/picks", json={"signup_id": ids[rsn], "pick_number": 1}
            )
            for rsn in ("P1", "P2")
        )
    )

    assert sorted([first.status_code, second.status_code]) == [200, 409]
    view = (await staff_client.get(draft)).json()
    drafted = [m for t in view["teams"] for m in t["members"] if m["pick_number"] == 1]
    assert len(drafted) == 1


async def test_draw_needs_two_captains(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, ids = await seed_event(seed_engine)
    draft = f"/frenzy/events/{event_id}/draft"
    setup = {"mode": "full", "captain_signup_ids": [ids["Cap A"], ids["Cap B"]]}
    assert (await staff_client.put(draft, json=setup)).status_code == 200
    signup = f"/frenzy/events/{event_id}/signups/{ids['Cap B']}"
    assert (await staff_client.delete(signup)).status_code == 204

    assert (await staff_client.post(f"{draft}/draw")).status_code == 409


async def test_start_with_empty_pool_completes(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, ids = await seed_event(seed_engine)
    for rsn in POOL:
        dropped = await staff_client.delete(
            f"/frenzy/events/{event_id}/signups/{ids[rsn]}"
        )
        assert dropped.status_code == 204
    draft = await draw(staff_client, event_id, ids)

    started = await staff_client.post(f"{draft}/start")

    assert started.json()["state"] == "complete", started.text


@pytest.mark.parametrize("mode", ["full", "top_picks"])
async def test_odd_pool_ends_one_team_short(
    staff_client: AsyncClient, seed_engine: AsyncEngine, mode: str
) -> None:
    event_id, ids = await seed_event(seed_engine)
    signup = f"/frenzy/events/{event_id}/signups/{ids['P6']}"
    assert (await staff_client.delete(signup)).status_code == 204
    draft = f"/frenzy/events/{event_id}/draft"
    setup = {
        "mode": mode,
        "top_picks": 1,
        "captain_signup_ids": [ids["Cap A"], ids["Cap B"]],
    }
    assert (await staff_client.put(draft, json=setup)).status_code == 200
    assert (await staff_client.post(f"{draft}/draw")).status_code == 200
    view = (await staff_client.post(f"{draft}/start")).json()

    for _ in POOL:
        if view["state"] != "picking":
            break
        pick = {
            "signup_id": view["pool"][0]["signup_id"],
            "pick_number": view["next_pick"],
        }
        view = (await staff_client.post(f"{draft}/picks", json=pick)).json()

    assert (view["state"], view["pool"]) == ("complete", [])
    sizes = sorted(len(r) for r in (await rosters(seed_engine, event_id)).values())
    assert sizes == [3, 4]

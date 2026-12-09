"""Staff edits, drops and subs of frenzy signups against the real database."""

from __future__ import annotations

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.tests.integration._frenzy_draft_seed import rosters, seed_event
from app.tests.integration._frenzy_signup_seed import (
    add_member,
    complete,
    draw,
    member_of,
)

pytestmark = pytest.mark.integration

_LATE = 800_001


async def test_staff_edit_moves_member_account(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, ids = await seed_event(seed_engine)
    member = await member_of(seed_engine, ids["P1"])
    _, alt_id = await add_member(seed_engine, member, ["P1", "P1 Alt"])
    (stranger_id,) = await add_member(seed_engine, 1, ["Stranger"])
    path = f"/frenzy/events/{event_id}/signups/{ids['P1']}"

    stranger = await staff_client.patch(path, json={"account_id": stranger_id})
    assert stranger.status_code == 422
    edit = {"account_id": alt_id, "wants_captain": True}
    assert (await staff_client.patch(path, json=edit)).status_code == 204

    accounts = (await staff_client.get(f"{path}/accounts")).json()
    assert [(a["rsn"], a["in_use"]) for a in accounts] == [
        ("P1", False),
        ("P1 Alt", True),
    ]
    listed = (await staff_client.get(f"/frenzy/events/{event_id}/signups")).json()
    row = next(s for s in listed["items"] if s["id"] == ids["P1"])
    assert (row["rsn"], row["wants_captain"]) == ("P1 Alt", True)


async def test_staff_drop_removes_captain_from_draft(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, ids = await seed_event(seed_engine)
    captains = [ids["Cap A"], ids["Cap B"], ids["P1"]]
    setup = {"mode": "full", "top_picks": 1, "captain_signup_ids": captains}
    draft = f"/frenzy/events/{event_id}/draft"
    assert (await staff_client.put(draft, json=setup)).status_code == 200

    signup = f"/frenzy/events/{event_id}/signups/{ids['P1']}"
    assert (await staff_client.delete(signup)).status_code == 204

    drawn = await staff_client.post(f"{draft}/draw")
    assert drawn.status_code == 200, drawn.text
    assert sorted(t["captain"]["rsn"] for t in drawn.json()["teams"]) == [
        "Cap A",
        "Cap B",
    ]


async def test_drop_then_sub_updates_team_roster(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, ids = await seed_event(seed_engine)
    await add_member(seed_engine, _LATE, ["Late Iron"])
    draft = await complete(staff_client, event_id, ids)
    view = (await staff_client.get(draft)).json()
    team = next(t for t in view["teams"] if "P3" in [m["rsn"] for m in t["members"]])

    dropped = f"/frenzy/events/{event_id}/signups/{ids['P3']}"
    assert (await staff_client.delete(dropped)).status_code == 204
    candidates = await staff_client.get(f"{draft}/subs/candidates")
    assert [c["rsn"] for c in candidates.json()] == ["Late Iron"]
    sub = {"team_id": team["team_id"], "discord_user_id": str(_LATE)}
    subbed = await staff_client.post(f"{draft}/subs", json=sub)
    assert subbed.status_code == 200, subbed.text

    roster = (await rosters(seed_engine, event_id))[team["name"]]
    assert "P3" not in roster
    assert roster[-1] == "Late Iron"
    members = next(t for t in subbed.json()["teams"] if t["team_id"] == team["team_id"])
    late = next(m for m in members["members"] if m["rsn"] == "Late Iron")
    assert late["pick_kind"] == "sub"


@pytest.mark.parametrize(
    ("method", "drawn", "rsn", "other_event", "code"),
    [
        ("delete", True, "Cap A", False, 409),
        ("patch", False, "P1", True, 404),
        ("delete", False, "P1", True, 404),
    ],
)
async def test_staff_signup_change_refusals(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    method: str,
    drawn: bool,
    rsn: str,
    other_event: bool,
    code: int,
) -> None:
    event_id, ids = await seed_event(seed_engine)
    if drawn:
        await draw(staff_client, event_id, ids)
    target = event_id + 1 if other_event else event_id
    path = f"/frenzy/events/{target}/signups/{ids[rsn]}"
    if method == "patch":
        resp = await staff_client.patch(path, json={"wants_captain": True})
    else:
        resp = await staff_client.delete(path)
    assert resp.status_code == code, resp.text


@pytest.mark.parametrize("finished", [False, True])
async def test_sub_refusals(
    staff_client: AsyncClient, seed_engine: AsyncEngine, finished: bool
) -> None:
    event_id, ids = await seed_event(seed_engine)
    if finished:
        draft = await complete(staff_client, event_id, ids)
    else:
        draft = await draw(staff_client, event_id, ids)
    view = (await staff_client.get(draft)).json()
    member = await member_of(seed_engine, ids["P1"])
    sub = {"team_id": view["teams"][0]["team_id"], "discord_user_id": str(member)}
    resp = await staff_client.post(f"{draft}/subs", json=sub)
    assert resp.status_code == 409, resp.text

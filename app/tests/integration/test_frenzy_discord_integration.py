"""The frenzy Discord seam on real Postgres and real Valkey pubsub."""

from __future__ import annotations

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.tests.integration._frenzy_discord_seed import (
    FIXTURES,
    KEY,
    drawn_event,
    fixture,
    listening,
    next_command,
    provision,
)
from app.tests.integration._frenzy_draft_seed import seed_event

pytestmark = [
    pytest.mark.integration,
    pytest.mark.xdist_group("valkey_pubsub"),
    pytest.mark.skipif(not FIXTURES.exists(), reason="root fixtures/ not present"),
]


@pytest.fixture(autouse=True)
def _metrics_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.dependencies._METRICS_API_KEY", KEY)


async def test_setup_publishes_the_contract_command(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, _ = await drawn_event(staff_client, seed_engine)
    async with listening() as pubsub:
        resp = await staff_client.post(f"/frenzy/events/{event_id}/discord/setup")
        assert resp.status_code == 200, resp.text
        command = await next_command(pubsub)

    expected = fixture()["command"]
    assert set(command) == set(expected)
    assert command["action"] == "setup"
    assert set(command["teams"][0]) == set(expected["teams"][0])
    assert len(command["teams"][0]["member_user_ids"]) == 1


async def test_result_records_then_teardown_clears(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, teams = await drawn_event(staff_client, seed_engine)
    status = f"/frenzy/events/{event_id}/discord"
    await provision(staff_client, event_id, teams)
    assert (await staff_client.get(status)).json() == {
        "provisioned": True,
        "team_count": 2,
        "provisioned_team_count": 2,
    }

    cleared = await staff_client.post(
        f"{status}/result",
        json=fixture()["teardown_result"],
        headers={"verification-code": KEY},
    )
    assert cleared.status_code == 204
    assert (await staff_client.get(status)).json()["provisioned"] is False


@pytest.mark.parametrize("change", ["team_name", "rules"])
async def test_changes_sync_with_existing_ids(
    staff_client: AsyncClient, seed_engine: AsyncEngine, change: str
) -> None:
    event_id, teams = await drawn_event(staff_client, seed_engine)
    await provision(staff_client, event_id, teams)
    async with listening() as pubsub:
        if change == "team_name":
            path = f"/frenzy/events/{event_id}/teams/{teams[0]['slug']}"
            await staff_client.patch(path, json={"name": "Abyssal Ashes"})
        else:
            path = f"/frenzy/events/{event_id}"
            await staff_client.patch(path, json={"rules": "Be kind."})
        command = await next_command(pubsub)

    assert command["action"] == "sync"
    assert command["category_id"] == str(fixture()["result"]["category_id"])
    first = next(t for t in command["teams"] if t["team_id"] == str(teams[0]["id"]))
    assert first["category_id"] == "7"
    if change == "team_name":
        assert first["name"] == "Abyssal Ashes"
    else:
        assert command["rules"] == "Be kind."


async def test_team_delete_publishes_teardown_team(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, teams = await drawn_event(staff_client, seed_engine)
    await provision(staff_client, event_id, teams)
    async with listening() as pubsub:
        path = f"/frenzy/events/{event_id}/teams/{teams[0]['slug']}"
        assert (await staff_client.delete(path)).status_code == 200
        command = await next_command(pubsub)

    expected = fixture()["teardown_team_command"]
    assert set(command) == set(expected)
    assert set(command["team"]) == set(expected["team"])
    assert command["team"]["category_id"] == "7"


@pytest.mark.parametrize(
    ("drawn", "path", "headers", "code"),
    [
        (False, "setup", {}, 409),
        (True, "sync", {}, 409),
        (True, "teardown", {}, 409),
        (True, "result", {"verification-code": "wrong"}, 401),
    ],
)
async def test_discord_route_refusals(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    drawn: bool,
    path: str,
    headers: dict[str, str],
    code: int,
) -> None:
    if drawn:
        event_id, _ = await drawn_event(staff_client, seed_engine)
    else:
        event_id, _ = await seed_event(seed_engine)
    body = fixture()["teardown_result"] if path == "result" else None
    resp = await staff_client.post(
        f"/frenzy/events/{event_id}/discord/{path}", json=body, headers=headers
    )
    assert resp.status_code == code, resp.text

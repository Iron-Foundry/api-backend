"""The frenzy standings card and the bot's start-up resync, on real Postgres and Valkey."""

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

pytestmark = [
    pytest.mark.integration,
    pytest.mark.xdist_group("valkey_pubsub"),
    pytest.mark.skipif(not FIXTURES.exists(), reason="root fixtures/ not present"),
]


@pytest.fixture(autouse=True)
def _metrics_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.dependencies._METRICS_API_KEY", KEY)


def _item(team_id: int) -> dict[str, object]:
    return {
        "discord_user_id": 900_002,
        "player_rsn": "P1",
        "source": "web",
        "submission_type": "item",
        "payload": {
            "team_id": team_id,
            "tier": "Tier 1",
            "source_name": "Vorkath",
            "item_name": "Vorkath's head",
            "quantity": 1,
        },
    }


async def test_submission_redraws_the_stored_standings_card(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, teams = await drawn_event(staff_client, seed_engine)
    await provision(staff_client, event_id, teams)
    report = fixture()["standings_report"]
    stored = await staff_client.post(
        f"/frenzy/events/{event_id}/discord/standings",
        json=report,
        headers={"verification-code": KEY},
    )
    assert stored.status_code == 204, stored.text

    async with listening() as pubsub:
        resp = await staff_client.post(
            f"/frenzy/events/{event_id}/submissions", json=_item(teams[0]["id"])
        )
        assert resp.status_code == 201, resp.text
        command = await next_command(pubsub, "standings")

    expected = fixture()["standings_command"]
    assert set(command) == set(expected)
    assert command["action"] == "standings"
    assert command["standings_message_id"] == str(report["standings_message_id"])
    assert set(command["teams"][0]) == set(expected["teams"][0])
    assert sorted(t["colour_index"] for t in command["teams"]) == [0, 1]


async def test_first_result_asks_for_the_card(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, teams = await drawn_event(staff_client, seed_engine)
    async with listening() as pubsub:
        await provision(staff_client, event_id, teams)
        command = await next_command(pubsub)

    assert command["action"] == "standings"
    assert command["standings_message_id"] is None
    assert command["standings_channel_id"] == str(
        fixture()["result"]["standings_channel_id"]
    )


async def test_resync_lists_only_events_with_channels(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, teams = await drawn_event(staff_client, seed_engine)
    await provision(staff_client, event_id, teams)
    detail = (await staff_client.get(f"/frenzy/events/{event_id}")).json()
    other = {"name": "No channels", "template_id": detail["template_id"]}
    assert (await staff_client.post("/frenzy/events", json=other)).status_code == 201

    resp = await staff_client.get(
        "/frenzy/discord/commands", headers={"verification-code": KEY}
    )
    assert resp.status_code == 200, resp.text
    commands = resp.json()
    assert [(c["action"], c["event_id"]) for c in commands] == [
        ("sync", str(event_id)),
        ("standings", str(event_id)),
    ]
    assert set(commands[0]) == set(fixture()["command"])

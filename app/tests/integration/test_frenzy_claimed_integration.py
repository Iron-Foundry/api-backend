"""A frenzy setup names the Discord ids other events hold, so the bot never claims them."""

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


async def test_setup_lists_other_events_ids_as_claimed(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    live_id, teams = await drawn_event(staff_client, seed_engine)
    await provision(staff_client, live_id, teams)
    detail = (await staff_client.get(f"/frenzy/events/{live_id}")).json()
    other = {"name": "Next Frenzy", "template_id": detail["template_id"]}
    created = await staff_client.post("/frenzy/events", json=other)
    new_id = created.json()["id"]
    team = {"name": "Abyssal Ashes", "slug": "abyssal-ashes"}
    added = await staff_client.post(f"/frenzy/events/{new_id}/teams", json=team)
    assert added.status_code == 201, added.text

    async with listening() as pubsub:
        resp = await staff_client.post(f"/frenzy/events/{new_id}/discord/setup")
        assert resp.status_code == 200, resp.text
        command = await next_command(pubsub)

    live = fixture()["result"]
    assert str(live["category_id"]) in command["claimed_ids"]
    assert str(live["teams"][0]["role_id"]) in command["claimed_ids"]
    assert {"7", "8"} <= set(command["claimed_ids"])

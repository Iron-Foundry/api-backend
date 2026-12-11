"""A staff review needs a note to reject and posts to the event feed, on the real database."""

from __future__ import annotations

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.tests.integration._frenzy_clansocket_seed import seed_team
from app.tests.integration._frenzy_feed_capture import FEED, capture_feed, feed_body

pytestmark = pytest.mark.integration

HEAD = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Vorkath's head"}


async def _pending(staff: AsyncClient, event_id: int, team_id: int) -> str:
    created = await staff.post(
        f"/frenzy/events/{event_id}/submissions",
        json={
            "discord_user_id": 900_001,
            "player_rsn": "Iron Ada",
            "source": "web",
            "submission_type": "item",
            "payload": {"team_id": team_id, **HEAD},
        },
    )
    assert created.status_code == 201, created.text
    return f"/frenzy/events/{event_id}/submissions/{created.json()['id']}"


async def test_rejection_needs_a_note(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    url = await _pending(staff_client, *await seed_team(seed_engine, []))

    resp = await staff_client.patch(
        url, json={"status": "rejected", "review_notes": " "}
    )

    assert resp.status_code == 422
    assert resp.json()["detail"] == "A rejection needs a note for the player."


async def test_rejection_posts_to_the_feed(
    staff_client: AsyncClient, seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    posted = capture_feed(monkeypatch)
    url = await _pending(staff_client, *await seed_team(seed_engine, [], feed=FEED))

    resp = await staff_client.patch(
        url, json={"status": "rejected", "review_notes": "No kill count."}
    )

    assert resp.is_success, resp.text
    assert posted[-1] == feed_body(
        "**Rejected** · Iron Ada (Anvil) · **Vorkath's head** from Vorkath"
    )


@pytest.mark.parametrize(
    ("address", "status", "stored"),
    [
        (FEED, 200, FEED),
        ("https://example.com/api/webhooks/1/x", 422, None),
        ("", 200, None),
    ],
)
async def test_feed_webhook_takes_discord_only(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    address: str,
    status: int,
    stored: str | None,
) -> None:
    event_id, _ = await seed_team(seed_engine, [])
    url = f"/frenzy/events/{event_id}"

    resp = await staff_client.patch(url, json={"feed_webhook_url": address})

    assert resp.status_code == status, resp.text
    assert (await staff_client.get(url)).json()["feed_webhook_url"] == stored

"""A signed-up player submits for their own team and withdraws, against the real database."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzyEvent
from app.tests.conftest import TEST_USER
from app.tests.integration._frenzy_clansocket_seed import seed_team
from app.tests.integration._frenzy_feed_capture import (
    FEED,
    capture_feed,
    feed_body,
    seed_proof,
)

pytestmark = pytest.mark.integration

PLAYER = int(TEST_USER["sub"])
OTHER = 900_009


def _head(proofs: list[str], **over: Any) -> dict[str, Any]:
    head = {
        "submission_type": "item",
        "tier": "Tier 1",
        "source_name": "Vorkath",
        "item_name": "Vorkath's head",
        "proof_asset_ids": proofs,
    }
    return {**head, **over}


async def test_player_submits_for_own_team(
    client: AsyncClient, seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    posted = capture_feed(monkeypatch)
    event_id, team_id = await seed_team(seed_engine, [], PLAYER, FEED)
    url = f"/frenzy/events/{event_id}/my-submissions"

    resp = await client.post(url, json=_head([await seed_proof(seed_engine, PLAYER)]))

    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert (
        body["team_id"],
        body["status"],
        body["auto_approved"],
        body["source"],
    ) == (team_id, "pending", False, "web")
    assert body["proof_urls"][0].startswith("/assets/file/")
    assert [s["id"] for s in (await client.get(url)).json()] == [body["id"]]
    assert posted == [
        feed_body("**Sent** · Iron Ada (Anvil) · **Vorkath's head** from Vorkath")
    ]


@pytest.mark.parametrize(
    ("signup_owner", "proof_owner", "over", "status"),
    [
        (OTHER, PLAYER, {}, 403),
        (PLAYER, PLAYER, {"item_name": "Draconic visage"}, 422),
        (PLAYER, OTHER, {}, 422),
    ],
)
async def test_bad_submission_is_refused(
    client: AsyncClient,
    seed_engine: AsyncEngine,
    signup_owner: int,
    proof_owner: int,
    over: dict[str, Any],
    status: int,
) -> None:
    event_id, _ = await seed_team(seed_engine, [], signup_owner)
    proof = await seed_proof(seed_engine, proof_owner)

    resp = await client.post(
        f"/frenzy/events/{event_id}/my-submissions", json=_head([proof], **over)
    )

    assert resp.status_code == status, resp.text
    mine = await client.get(f"/frenzy/events/{event_id}/my-submissions")
    assert mine.json() == []


@pytest.mark.parametrize(
    ("active", "ends_in"), [(False, None), (True, timedelta(hours=-1))]
)
async def test_closed_event_refuses_submission(
    client: AsyncClient,
    seed_engine: AsyncEngine,
    active: bool,
    ends_in: timedelta | None,
) -> None:
    event_id, _ = await seed_team(seed_engine, [], PLAYER)
    async with AsyncSession(seed_engine) as session:
        event = await session.get(FrenzyEvent, event_id)
        assert event is not None
        event.is_active = active
        event.ends_at = datetime.now(UTC) + ends_in if ends_in else None
        await session.commit()
    proof = await seed_proof(seed_engine, PLAYER)

    resp = await client.post(
        f"/frenzy/events/{event_id}/my-submissions", json=_head([proof])
    )

    assert resp.status_code == 409
    assert resp.json()["detail"] == "The event is not running."


@pytest.mark.parametrize(("trusted", "status"), [([], 204), (["web"], 409)])
async def test_only_pending_submission_withdraws(
    client: AsyncClient, seed_engine: AsyncEngine, trusted: list[str], status: int
) -> None:
    event_id, _ = await seed_team(seed_engine, trusted, PLAYER)
    url = f"/frenzy/events/{event_id}/my-submissions"
    created = await client.post(
        url, json=_head([await seed_proof(seed_engine, PLAYER)])
    )

    resp = await client.delete(f"{url}/{created.json()['id']}")

    assert resp.status_code == status, resp.text
    assert len((await client.get(url)).json()) == (status != 204)

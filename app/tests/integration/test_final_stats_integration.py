"""A ClanSocket batch's snapshots become the member's Final Stats, on the real stores."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx2
import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import Event
from app.services.osrsclans import client
from app.tests._clansocket_shapes import identity_frame, signed_request
from app.tests._clansocket_snapshot_shapes import catalog_frame, log_frame, tasks_frame
from app.tests._loot_rate_shapes import loot_rate
from app.tests._osrsclans_shapes import page

pytestmark = pytest.mark.integration

RATES = page(
    [
        loot_rate(itemId=21992, itemName="Vorki", chance=1 / 3000),
        loot_rate(itemId=11286, itemName="Draconic visage", chance=1 / 5000),
        loot_rate(itemId=13576, itemName="Dragon warhammer", chance=1 / 5000),
    ]
)


async def _seed_loot(engine: AsyncEngine) -> None:
    drops = [("Draconic visage", 3_800_000), ("Draconic visage", 3_750_000)]
    drops += [("Dragon warhammer", 21_400_000), ("Abyssal whip", 1_480_000)]
    async with AsyncSession(engine) as session:
        for name, value in drops:
            session.add(
                Event(
                    type="loot",
                    timestamp=datetime.now(UTC),
                    player_name="iron ada",
                    data={"item_name": name, "coin_value": value},
                )
            )
        await session.commit()


async def test_final_stats_from_snapshots(
    anon_client: AsyncClient, seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        client,
        "_transport",
        httpx2.MockTransport(lambda _request: httpx2.Response(200, json=RATES)),
    )
    await _seed_loot(seed_engine)
    frames = [
        identity_frame("Iron Ada"),
        catalog_frame([(1, "EASY", 1), (2, "EASY", 1), (3, "HARD", 3)]),
        tasks_frame([1, 3]),
        log_frame([(13576, "Dragon warhammer"), (21992, "Vorki"), (526, "Bones")]),
    ]
    body, headers = signed_request(frames, "d-final-stats")
    assert (
        await anon_client.post("/clansocket/batches", content=body, headers=headers)
    ).is_success

    resp = await anon_client.get("/clansocket/final-stats/Iron Ada")

    assert resp.status_code == 200, resp.text
    stats = resp.json()
    assert [i["item_name"] for i in stats["notable_items"]] == [
        "Dragon warhammer",
        "Draconic visage",
        "Abyssal whip",
    ]
    log = stats["collection_log"]
    assert [(i["name"], i["one_in"]) for i in log["rarest"]] == [
        ("Vorki", 3000),
        ("Bones", None),
    ]
    tiers = {
        t["tier"]: (t["done"], t["total"])
        for t in stats["combat_achievements"]["tiers"]
    }
    assert (tiers["Easy"], tiers["Hard"]) == ((1, 2), (1, 1))
    assert stats["combat_achievements"]["points"] == 4


async def test_final_stats_without_snapshots_is_null(anon_client: AsyncClient) -> None:
    resp = await anon_client.get("/clansocket/final-stats/Nobody")

    assert resp.status_code == 200, resp.text
    assert resp.json() == {
        "rsn": "Nobody",
        "notable_items": [],
        "collection_log": None,
        "combat_achievements": None,
    }

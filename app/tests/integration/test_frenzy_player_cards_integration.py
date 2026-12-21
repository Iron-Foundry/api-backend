"""The player cards route serves each player's sources, drops, WOM stats and models."""

from __future__ import annotations

import os
from unittest.mock import AsyncMock, patch

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from valkey.asyncio import Valkey

from app.services.frenzy_player_cards import service as cards_service
from app.services.frenzy_player_cards.service import FrenzyPlayerCardsService
from app.services.frenzy_player_cards.store import (
    claim_key,
    models_key,
    prices_key,
    stats_key,
)
from app.services.http import WiseOldManHandler
from app.tests.integration._frenzy_player_cards_seed import (
    GEAR,
    HEAD_ICON,
    MODELS,
    PRICES,
    gains,
    hiscore,
    seed_event,
)

pytestmark = pytest.mark.integration


async def test_cards_carry_sources_stats_and_models(
    anon_client: AsyncClient, seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    event_id = await seed_event(seed_engine)
    valkey = Valkey.from_url(os.environ["VALKEY_URI"])
    await valkey.delete(
        stats_key(event_id),
        models_key(event_id),
        prices_key(event_id),
        claim_key(event_id),
    )
    before = (await anon_client.get("/frenzy/active/players")).json()
    monkeypatch.setattr(cards_service, "boss_models", AsyncMock(return_value=MODELS))
    monkeypatch.setattr(cards_service, "gear_models", AsyncMock(return_value=GEAR))
    monkeypatch.setattr(cards_service, "item_prices", AsyncMock(return_value=PRICES))
    factory = async_sessionmaker(seed_engine, expire_on_commit=False)
    with (
        patch.object(
            WiseOldManHandler,
            "get_group_bulk_hiscores",
            AsyncMock(return_value=[hiscore()]),
        ),
        patch.object(
            WiseOldManHandler, "get_group_gains", AsyncMock(side_effect=gains)
        ),
    ):
        await FrenzyPlayerCardsService(factory, valkey, 9403).refresh()
    await valkey.aclose()

    cards = (await anon_client.get("/frenzy/active/players")).json()
    ada, bo = (
        next(p for p in cards["players"] if p["rsn"] == n)
        for n in ("Iron Ada", "Iron Bo")
    )

    assert before["models"] is None and before["players"][0]["stats"] is None
    assert before["players"][0]["drops"][0]["price"] is None
    assert ada["drops"] == [{"icon_url": HEAD_ICON, "drop_denom": 50, "price": 75_000}]
    assert ada["sources"] == [
        {
            "name": "Vorkath",
            "group": "card",
            "parts": {
                "items": 120.0,
                "multipliers": 0.0,
                "frenzy": 30.0,
                "activities": 0.0,
                "milestones": 0.0,
            },
        }
    ]
    assert ada["stats"]["event"] == {"ehb": 20.0, "ehp": 0.0, "xp": 4_000_000}
    assert ada["stats"]["luck"] == {"drops": 1, "expected": 1.0, "ratio": 1.0}
    assert [d["points"] for d in ada["stats"]["days"]] == [150, 0]
    assert ada["stats"]["cards"] == [{"card": "Vorkath", "kc": 150}]
    assert bo["stats"] is None
    assert cards["models"] == {"bosses": MODELS, "gear": GEAR}

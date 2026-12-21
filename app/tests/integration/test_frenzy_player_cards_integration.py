"""The player cards route serves each player's sources, the service's WOM stats and models."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from httpx2 import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTemplate
from app.services.frenzy_player_cards import service as cards_service
from app.services.frenzy_player_cards.service import FrenzyPlayerCardsService
from app.services.frenzy_player_cards.store import claim_key, models_key, stats_key
from app.services.http import WiseOldManHandler
from app.tests.integration._frenzy_clansocket_seed import seed_team

pytestmark = pytest.mark.integration

START = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)
END = datetime(2026, 12, 12, 22, 59, tzinfo=UTC)
HEAD = {"name": "Vorkath's head", "points": 120, "drop_denom": 50}
TIERS = {"Tier 1": {"order": 0, "sources": [{"name": "Vorkath", "items": [HEAD]}]}}
MODELS = {"Vorkath": "https://osrsclans.cc/api/v1/osrs/npcs/8061/animations/7948.glb"}
GEAR = {"zenyte": "https://osrsclans.cc/api/v1/osrs/outfits/0.glb?item=1&animation=808"}


def _drop(event_id: int, team_id: int, rsn: str) -> FrenzySubmission:
    payload = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": HEAD["name"]}
    at = datetime(2026, 12, 11, 18, 0, tzinfo=UTC)
    return FrenzySubmission(
        event_id=event_id,
        team_id=team_id,
        discord_user_id=900_001,
        player_rsn=rsn,
        source="web",
        submission_type="item",
        payload=payload,
        status="approved",
        submitted_at=at,
        created_at=at,
    )


def _hiscore() -> dict[str, Any]:
    overall = {"metric": "overall", "experience": 300_000_000, "level": 2277}
    return {
        "player": {
            "username": "iron ada",
            "type": "ironman",
            "ehb": 900.4,
            "ehp": 1500.2,
        },
        "data": {"data": {"skills": {"overall": overall}}},
    }


async def _gains(
    _group: int, metric: str, _start: datetime, end: datetime
) -> list[Any]:
    values = {"vorkath": (100.0, 150.0), "ehb": (500.0, 520.0), "overall": (0.0, 4e6)}
    first, last = values.get(metric, (0.0, 0.0))
    if metric == "ehb" and end < START:
        return [{"player": {"username": "iron ada"}, "data": {"end": first}}]
    data = {"start": first, "end": last, "gained": last - first}
    return [{"player": {"username": "iron ada"}, "data": data}]


async def _seed(engine: AsyncEngine) -> int:
    event_id, team_id = await seed_team(engine, [])
    async with AsyncSession(engine) as session:
        event = await session.get(FrenzyEvent, event_id)
        assert event is not None
        event.starts_at, event.ends_at = START, END
        await session.execute(
            update(FrenzyTemplate)
            .where(FrenzyTemplate.id == event.template_id)
            .values(tiers=TIERS)
        )
        session.add_all(
            [_drop(event_id, team_id, "Iron Ada"), _drop(event_id, team_id, "Iron Bo")]
        )
        await session.commit()
    return event_id


async def test_cards_carry_sources_stats_and_models(
    anon_client: AsyncClient, seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    event_id = await _seed(seed_engine)
    valkey = Valkey.from_url(os.environ["VALKEY_URI"])
    await valkey.delete(stats_key(event_id), models_key(event_id), claim_key(event_id))
    before = (await anon_client.get("/frenzy/active/players")).json()
    monkeypatch.setattr(cards_service, "boss_models", AsyncMock(return_value=MODELS))
    monkeypatch.setattr(cards_service, "gear_models", AsyncMock(return_value=GEAR))
    factory = async_sessionmaker(seed_engine, expire_on_commit=False)
    with (
        patch.object(
            WiseOldManHandler,
            "get_group_bulk_hiscores",
            AsyncMock(return_value=[_hiscore()]),
        ),
        patch.object(
            WiseOldManHandler, "get_group_gains", AsyncMock(side_effect=_gains)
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

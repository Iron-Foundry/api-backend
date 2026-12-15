"""Clan game lines when a team finishes a multiplier or a Frenzy card, or climbs."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy import null, update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzyEvent, FrenzyTeam, FrenzyTemplate
from app.tests.integration._osrsclans_broadcast_capture import capture_broadcasts

pytestmark = pytest.mark.integration

SENDER = "<col=c95f00>Frenzy:</col>"
TIERS: dict[str, Any] = {
    "Tier 1": {
        "order": 0,
        "sources": [
            {"name": "Vorkath", "items": [{"name": "Vorkath's head", "points": 100}]},
            {
                "name": "Zulrah",
                "items": [
                    {"name": "Tanzanite fang", "points": 50},
                    {"name": "Dragon pickaxe", "points": 50},
                ],
            },
        ],
    }
}
FANG_BONUS = {
    "name": "Fang bonus",
    "requirement": ["Tanzanite fang"],
    "affects": ["Zulrah"],
    "factor": 1.5,
}


async def _seed(engine: AsyncEngine) -> tuple[int, dict[str, int]]:
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session:
        template = FrenzyTemplate(
            name="Lines",
            tiers=TIERS,
            multipliers=[FANG_BONUS],
            created_at=now,
            updated_at=now,
        )
        session.add(template)
        await session.flush()
        event = FrenzyEvent(
            name="Winter Frenzy",
            template_id=template.id,
            trusted_sources=["web"],
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        session.add(event)
        await session.flush()
        teams = [
            FrenzyTeam(event_id=event.id, name=name, slug=name.lower(), updated_at=now)
            for name in ("Anvil", "Bellows")
        ]
        session.add_all(teams)
        await session.flush()
        ids = (event.id, {team.name: team.id for team in teams})
        await session.commit()
    return ids


async def _drop(
    staff: AsyncClient, event_id: int, team_id: int, source: str, item: str
) -> None:
    created = await staff.post(
        f"/frenzy/events/{event_id}/submissions",
        json={
            "discord_user_id": 900_001,
            "player_rsn": "Iron Ada",
            "source": "web",
            "submission_type": "item",
            "payload": {
                "team_id": team_id,
                "tier": "Tier 1",
                "source_name": source,
                "item_name": item,
            },
        },
    )
    assert created.status_code == 201, created.text


def _messages(sent: list[dict[str, Any]]) -> list[str]:
    return [line["message"] for line in sent]


async def test_finish_and_climb_reach_clan(
    staff_client: AsyncClient, seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent = capture_broadcasts(monkeypatch)
    event_id, teams = await _seed(seed_engine)

    await _drop(staff_client, event_id, teams["Bellows"], "Zulrah", "Tanzanite fang")
    await _drop(staff_client, event_id, teams["Anvil"], "Vorkath", "Vorkath's head")

    assert _messages(sent) == [
        f"{SENDER} Bellows finished the Fang bonus multiplier",
        f"{SENDER} Anvil finished Frenzy on Vorkath (Tier 1)",
        f"{SENDER} Anvil passed Bellows and are now #1",
    ]


async def test_event_without_marks_sends_nothing(
    staff_client: AsyncClient, seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent = capture_broadcasts(monkeypatch)
    event_id, teams = await _seed(seed_engine)
    async with AsyncSession(seed_engine) as session:
        await session.execute(
            update(FrenzyEvent)
            .where(FrenzyEvent.id == event_id)
            .values(announced_progress=null())
        )
        await session.commit()

    await _drop(staff_client, event_id, teams["Anvil"], "Vorkath", "Vorkath's head")
    await _drop(staff_client, event_id, teams["Bellows"], "Zulrah", "Tanzanite fang")

    assert _messages(sent) == [f"{SENDER} Bellows finished the Fang bonus multiplier"]

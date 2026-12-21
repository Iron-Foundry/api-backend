"""The seed of the player cards integration test: one event with a Vorkath card, two drops,
and the Wise Old Man answers the service reads."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTemplate
from app.tests.integration._frenzy_clansocket_seed import seed_team

START = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)
END = datetime(2026, 12, 12, 22, 59, tzinfo=UTC)
HEAD_ICON = "https://api.ironfoundry.cc/reference/osrs/images/items/21907.webp"
HEAD = {
    "name": "Vorkath's head",
    "points": 120,
    "drop_denom": 50,
    "icon_url": HEAD_ICON,
    "rate_source": "Vorkath#Post-quest",
}
PRICES = {"Vorkath#Post-quest": {"Vorkath's head": 75_000}}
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


def hiscore() -> dict[str, Any]:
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


async def gains(_group: int, metric: str, _start: datetime, end: datetime) -> list[Any]:
    values = {"vorkath": (100.0, 150.0), "ehb": (500.0, 520.0), "overall": (0.0, 4e6)}
    first, last = values.get(metric, (0.0, 0.0))
    if metric == "ehb" and end < START:
        return [{"player": {"username": "iron ada"}, "data": {"end": first}}]
    data = {"start": first, "end": last, "gained": last - first}
    return [{"player": {"username": "iron ada"}, "data": data}]


async def seed_event(engine: AsyncEngine) -> int:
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

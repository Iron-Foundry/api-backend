"""A template save that renames a card or a tier carries the card's drops along."""

from __future__ import annotations

import copy
from datetime import UTC, datetime
from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam
from app.tests._frenzy_card import TIERS
from app.tests.integration._frenzy_clansocket_seed import seed_team

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
HEAD = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Vorkath's head"}


async def _seed(engine: AsyncEngine) -> tuple[int, int, int]:
    """One approved Vorkath's head, counted in the team's progress."""
    event_id, team_id = await seed_team(engine, [])
    async with AsyncSession(engine) as session:
        event = await session.get(FrenzyEvent, event_id)
        team = await session.get(FrenzyTeam, team_id)
        assert event is not None and team is not None
        team.item_progress = {"Tier 1.Vorkath.Vorkath's head": 1}
        sub = FrenzySubmission(
            event_id=event_id,
            team_id=team_id,
            discord_user_id=900_001,
            player_rsn="Iron Ada",
            source="clansocket",
            submission_type="item",
            payload=HEAD,
            status="approved",
            submitted_at=NOW,
            created_at=NOW,
        )
        session.add(sub)
        await session.flush()
        ids = (event.template_id, team_id, sub.id)
        await session.commit()
    return ids


def _card_renamed() -> dict[str, Any]:
    tiers = copy.deepcopy(TIERS)
    tiers["Tier 1"]["sources"][0]["name"] = "Vorkath Misc"
    return tiers


def _tier_renamed() -> dict[str, Any]:
    tiers = copy.deepcopy(TIERS)
    return {"Bosses": tiers["Tier 1"]}


@pytest.mark.parametrize(
    ("tiers", "tier", "card"),
    [
        (_card_renamed(), "Tier 1", "Vorkath Misc"),
        (_tier_renamed(), "Bosses", "Vorkath"),
    ],
)
async def test_renamed_card_keeps_its_drops(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    tiers: dict[str, Any],
    tier: str,
    card: str,
) -> None:
    template_id, team_id, sub_id = await _seed(seed_engine)

    resp = await staff_client.put(
        f"/frenzy/templates/{template_id}", json={"name": "Seeded", "tiers": tiers}
    )

    assert resp.status_code == 200, resp.text
    async with AsyncSession(seed_engine) as session:
        sub = await session.get(FrenzySubmission, sub_id)
        team = await session.get(FrenzyTeam, team_id)
    assert sub is not None and team is not None
    assert (sub.payload["tier"], sub.payload["source_name"]) == (tier, card)
    assert team.item_progress == {f"{tier}.{card}.Vorkath's head": 1}

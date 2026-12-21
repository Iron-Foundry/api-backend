"""A Wise Old Man milestone's points reach the players who made the gain."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx2 import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzyEvent, FrenzyTemplate
from app.routers.frenzy import event_wom
from app.services.http import WiseOldManHandler
from app.tests.integration._frenzy_clansocket_seed import seed_team
from app.tests.integration._wom_ids import fresh_comp_id

pytestmark = pytest.mark.integration

VORKATH = {"name": "Vorkath", "tier1": 10, "tier1_points": 5}
DETAILS = {
    "metrics": [{"metric": "vorkath"}],
    "participations": [
        {
            "player": {"displayName": "Iron Ada"},
            "deltas": [{"metric": "vorkath", "values": {"gained": 12}}],
        }
    ],
}


async def test_wom_milestone_counts_for_the_player(
    staff_client: AsyncClient,
    anon_client: AsyncClient,
    seed_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(event_wom, "_WOM_GROUP_KEY", "key")
    event_id, _team_id = await seed_team(seed_engine, [])
    async with AsyncSession(seed_engine) as session:
        event = await session.get(FrenzyEvent, event_id)
        assert event is not None
        event.wom_comp_id = fresh_comp_id()
        await session.execute(
            update(FrenzyTemplate)
            .where(FrenzyTemplate.id == event.template_id)
            .values(milestones={"killcount": [VORKATH]})
        )
        await session.commit()

    details = AsyncMock(return_value=DETAILS)
    with patch.object(WiseOldManHandler, "get_competition_details", details):
        synced = await staff_client.post(f"/frenzy/events/{event_id}/sync-wom")
    assert synced.status_code == 200, synced.text

    team = (await anon_client.get("/frenzy/active/teams/anvil")).json()
    history = (await anon_client.get("/frenzy/active/teams/anvil/history")).json()

    assert team["player_contribution"] == {"Iron Ada": 5}
    assert history["player_contribution"] == {"Iron Ada": 5}
    assert sum(team["player_contribution"].values()) == team["scores"]["total"]

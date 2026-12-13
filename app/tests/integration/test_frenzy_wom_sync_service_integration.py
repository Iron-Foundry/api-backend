"""The background WOM sync keeps syncing the other events when one fails."""

from __future__ import annotations

import os
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzyTeam, FrenzyTemplate
from app.services.frenzy_wom_sync import FrenzyWomSyncService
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


async def _linked_event(engine: AsyncEngine, comp_id: int) -> int:
    event_id, team_id = await seed_team(engine, [])
    async with AsyncSession(engine) as session:
        event = await session.get(FrenzyEvent, event_id)
        assert event is not None
        event.wom_comp_id = comp_id
        await session.execute(
            update(FrenzyTemplate)
            .where(FrenzyTemplate.id == event.template_id)
            .values(milestones={"killcount": [VORKATH]})
        )
        await session.commit()
    return team_id


@pytest.mark.usefixtures("_truncate")
async def test_failed_event_does_not_skip_next(seed_engine: AsyncEngine) -> None:
    broken, healthy = fresh_comp_id(), fresh_comp_id() + 1
    await _linked_event(seed_engine, broken)
    team_id = await _linked_event(seed_engine, healthy)

    async def details(comp_id: int) -> dict[str, Any]:
        if comp_id == broken:
            raise RuntimeError("WOM is down")
        return DETAILS

    valkey = Valkey.from_url(os.environ["VALKEY_URI"])
    factory = async_sessionmaker(seed_engine, expire_on_commit=False)
    service = FrenzyWomSyncService(factory, valkey, "key")
    with patch.object(
        WiseOldManHandler, "get_competition_details", AsyncMock(side_effect=details)
    ):
        await service._sync_active()
    await valkey.aclose()

    async with AsyncSession(seed_engine) as session:
        team = await session.get(FrenzyTeam, team_id)
        assert team is not None
        assert team.milestone_progress == {"Vorkath": 12}

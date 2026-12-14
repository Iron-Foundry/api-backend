"""Staff Sync reads tracked frenzy progress from the linked WOM competition."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, patch

import httpx2
import pytest
from httpx2 import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzyTeam, FrenzyTemplate
from app.routers.frenzy import event_wom
from app.routers.frenzy._wom_read_gap import claim_read
from app.services.http import WiseOldManHandler
from app.tests.integration._frenzy_clansocket_seed import seed_team
from app.tests.integration._wom_ids import fresh_comp_id

pytestmark = pytest.mark.integration

VORKATH = {"name": "Vorkath", "tier1": 10, "tier1_points": 5}
BEFORE = {"metrics": [], "participations": []}
AFTER = {
    "metrics": [{"metric": "vorkath"}],
    "participations": [
        {
            "player": {"displayName": "Iron Ada"},
            "deltas": [{"metric": "vorkath", "values": {"gained": 12}}],
        },
        {
            "player": {"displayName": "Stranger"},
            "deltas": [{"metric": "vorkath", "values": {"gained": 50}}],
        },
    ],
}


async def _seed(engine: AsyncEngine, comp_id: int) -> tuple[int, int]:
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
    return event_id, team_id


@pytest.mark.parametrize(("group_key", "status"), [("key", 200), (None, 409)])
async def test_sync_adds_metric_then_scores(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
    group_key: str | None,
    status: int,
) -> None:
    monkeypatch.setattr(event_wom, "_WOM_GROUP_KEY", group_key)
    comp_id = fresh_comp_id()
    event_id, team_id = await _seed(seed_engine, comp_id)
    details = AsyncMock(side_effect=[BEFORE, AFTER])
    edit = AsyncMock(return_value={})

    with (
        patch.object(WiseOldManHandler, "get_competition_details", details),
        patch.object(WiseOldManHandler, "edit_competition", edit),
    ):
        resp = await staff_client.post(f"/frenzy/events/{event_id}/sync-wom")

    assert resp.status_code == status, resp.text
    async with AsyncSession(seed_engine) as session:
        team = await session.get(FrenzyTeam, team_id)
        assert team is not None
        progress: dict[str, Any] = team.milestone_progress
    if status == 200:
        edit.assert_awaited_once_with(
            comp_id, {"metrics": ["vorkath"], "verificationCode": "key"}
        )
        assert progress == {"Vorkath": 12}
    else:
        assert progress == {}


async def test_refused_metric_change_still_scores(
    staff_client: AsyncClient, seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(event_wom, "_WOM_GROUP_KEY", "key")
    event_id, team_id = await _seed(seed_engine, fresh_comp_id())
    async with AsyncSession(seed_engine) as session:
        event = await session.get(FrenzyEvent, event_id)
        assert event is not None
        zulrah = {"name": "Zulrah", "tier1": 10, "tier1_points": 5}
        await session.execute(
            update(FrenzyTemplate)
            .where(FrenzyTemplate.id == event.template_id)
            .values(milestones={"killcount": [VORKATH, zulrah]})
        )
        await session.commit()
    url = "https://api.wiseoldman.net/v2/competitions/1"
    refusal = httpx2.Response(400, request=httpx2.Request("PUT", url))
    edit = AsyncMock(
        side_effect=httpx2.HTTPStatusError(
            "400", request=refusal.request, response=refusal
        )
    )

    with (
        patch.object(
            WiseOldManHandler, "get_competition_details", AsyncMock(return_value=AFTER)
        ),
        patch.object(WiseOldManHandler, "edit_competition", edit),
    ):
        resp = await staff_client.post(f"/frenzy/events/{event_id}/sync-wom")

    assert resp.status_code == 200, resp.text
    async with AsyncSession(seed_engine) as session:
        team = await session.get(FrenzyTeam, team_id)
        assert team is not None
        assert team.milestone_progress == {"Vorkath": 12, "Zulrah": 0}


async def test_manual_sync_overrides_the_read_gap(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
    _env: dict[str, str],
) -> None:
    monkeypatch.setattr(event_wom, "_WOM_GROUP_KEY", "key")
    comp_id = fresh_comp_id()
    event_id, _ = await _seed(seed_engine, comp_id)
    valkey = Valkey.from_url(_env["valkey_uri"])
    details = AsyncMock(side_effect=[BEFORE, AFTER])

    try:
        background_first = await claim_read(valkey, comp_id)
        with (
            patch.object(WiseOldManHandler, "get_competition_details", details),
            patch.object(WiseOldManHandler, "edit_competition", AsyncMock()),
        ):
            manual = await staff_client.post(f"/frenzy/events/{event_id}/sync-wom")
        background_after = await claim_read(valkey, comp_id)
    finally:
        await valkey.aclose()

    assert manual.status_code == 200, manual.text
    assert (background_first, background_after) == (True, False)

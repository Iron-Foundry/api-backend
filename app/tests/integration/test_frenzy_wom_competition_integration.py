"""Staff create the event's WOM competition, and Sync keeps its teams ours."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzyEvent
from app.routers.frenzy import event_wom, wom_competition
from app.services.http import WiseOldManHandler
from app.tests.integration._frenzy_clansocket_seed import seed_team
from app.tests.integration._wom_ids import fresh_comp_id

pytestmark = pytest.mark.integration


async def _seed(engine: AsyncEngine, comp_id: int | None) -> int:
    event_id, _ = await seed_team(engine, [])
    async with AsyncSession(engine) as session:
        event = await session.get(FrenzyEvent, event_id)
        assert event is not None
        event.ends_at = datetime.now(UTC) + timedelta(days=7)
        event.wom_comp_id = comp_id
        await session.commit()
    return event_id


async def test_create_links_a_team_competition(
    staff_client: AsyncClient, seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(wom_competition, "_WOM_GROUP_KEY", "key")
    event_id = await _seed(seed_engine, None)
    create = AsyncMock(return_value={"competition": {"id": 555}})

    with patch.object(WiseOldManHandler, "create_competition", create):
        resp = await staff_client.post(f"/frenzy/events/{event_id}/wom-competition")

    assert resp.status_code == 201, resp.text
    assert create.await_args is not None
    payload: dict[str, Any] = create.await_args.args[0]
    assert payload["teams"] == [{"name": "Anvil", "participants": ["Iron Ada"]}]
    assert (payload["title"], payload["metrics"]) == ("Winter Frenzy", ["overall"])
    async with AsyncSession(seed_engine) as session:
        event = await session.get(FrenzyEvent, event_id)
        assert event is not None and event.wom_comp_id == 555


def _details(team: str) -> dict[str, Any]:
    return {
        "type": "team",
        "metrics": [],
        "participations": [
            {
                "teamName": team,
                "player": {"id": 4, "username": "iron ada"},
                "deltas": [],
            }
        ],
    }


@pytest.mark.parametrize(("held_team", "pushed"), [("Anvil", False), ("Old", True)])
async def test_sync_pushes_teams_that_differ(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
    held_team: str,
    pushed: bool,
) -> None:
    monkeypatch.setattr(event_wom, "_WOM_GROUP_KEY", "key")
    comp_id = fresh_comp_id()
    event_id = await _seed(seed_engine, comp_id)
    details = AsyncMock(side_effect=[_details(held_team), _details("Anvil")])
    edit = AsyncMock(return_value={})

    with (
        patch.object(WiseOldManHandler, "get_competition_details", details),
        patch.object(WiseOldManHandler, "edit_competition", edit),
    ):
        resp = await staff_client.post(f"/frenzy/events/{event_id}/sync-wom")

    assert resp.status_code == 200, resp.text
    teams = [{"name": "Anvil", "participants": ["iron ada"]}]
    push = (comp_id, {"teams": teams, "verificationCode": "key"})
    assert [c.args for c in edit.await_args_list] == ([push] if pushed else [])

"""Staff clear or swap an event's WOM competition, and the old competition's gains go."""

from __future__ import annotations

from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzyEvent, FrenzyTeam
from app.tests.integration._frenzy_clansocket_seed import seed_team
from app.tests.integration._wom_ids import fresh_comp_id

pytestmark = pytest.mark.integration

OLD_GAINS = {"activity": {}, "milestone": {"Vorkath": 40}}


async def _seed(engine: AsyncEngine, comp_id: int) -> tuple[int, int]:
    event_id, team_id = await seed_team(engine, [])
    async with AsyncSession(engine) as session:
        event = await session.get(FrenzyEvent, event_id)
        team = await session.get(FrenzyTeam, team_id)
        assert event is not None and team is not None
        event.wom_comp_id = comp_id
        team.wom_progress = OLD_GAINS
        await session.commit()
    return event_id, team_id


async def _state(engine: AsyncEngine, event_id: int, team_id: int) -> tuple[Any, ...]:
    async with AsyncSession(engine) as session:
        event = await session.get(FrenzyEvent, event_id)
        team = await session.get(FrenzyTeam, team_id)
        assert event is not None and team is not None
        return event.wom_comp_id, team.wom_progress


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ({"wom_comp_id": None}, (None, {})),
        ({"wom_comp_id": 4242}, (4242, {})),
        ({"name": "Winter Frenzy"}, ("kept", OLD_GAINS)),
    ],
    ids=["clear", "swap", "untouched"],
)
async def test_patch_clears_or_swaps_the_competition(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    body: dict[str, Any],
    expected: tuple[Any, ...],
) -> None:
    comp_id = fresh_comp_id()
    event_id, team_id = await _seed(seed_engine, comp_id)

    resp = await staff_client.patch(f"/frenzy/events/{event_id}", json=body)

    assert resp.status_code == 200, resp.text
    held, gains = await _state(seed_engine, event_id, team_id)
    assert (held, gains) == (
        comp_id if expected[0] == "kept" else expected[0],
        expected[1],
    )

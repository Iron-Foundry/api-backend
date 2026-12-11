"""Staff submit and review frenzy submissions, against the real database."""

from __future__ import annotations

from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzySubmission, FrenzyTeam
from app.tests.integration._frenzy_clansocket_seed import seed_team

pytestmark = pytest.mark.integration


def _item(team_id: int, **payload: Any) -> dict[str, Any]:
    head = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Vorkath's head"}
    return {
        "discord_user_id": 900_001,
        "player_rsn": "Iron Ada",
        "source": "web",
        "submission_type": "item",
        "payload": {"team_id": team_id, **head, **payload},
    }


async def _item_progress(engine: AsyncEngine, team_id: int) -> dict[str, Any]:
    async with AsyncSession(engine) as session:
        team = await session.get(FrenzyTeam, team_id)
        assert team is not None
        return dict(team.item_progress)


async def test_reopened_submission_loses_its_points(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, team_id = await seed_team(seed_engine, [])
    base = f"/frenzy/events/{event_id}/submissions"
    created = await staff_client.post(base, json=_item(team_id))
    assert created.status_code == 201, created.text
    url = f"{base}/{created.json()['id']}"
    assert (await staff_client.patch(url, json={"status": "approved"})).is_success
    assert await _item_progress(seed_engine, team_id) == {
        "Tier 1.Vorkath.Vorkath's head": 1
    }

    reopened = await staff_client.patch(url, json={"status": "pending"})

    assert reopened.is_success, reopened.text
    assert await _item_progress(seed_engine, team_id) == {}


FANG = {"tier": "Tier 1", "source_name": "Zulrah", "item_name": "Tanzanite fang"}


@pytest.mark.parametrize(
    ("entry", "code", "progress"),
    [
        (FANG, 200, {"Tier 1.Zulrah.Tanzanite fang": 1}),
        ({**FANG, "source_name": "Vorkath"}, 422, {}),
    ],
)
async def test_review_moves_item_to_card_entry(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    entry: dict[str, str],
    code: int,
    progress: dict[str, int],
) -> None:
    event_id, team_id = await seed_team(seed_engine, [])
    base = f"/frenzy/events/{event_id}/submissions"
    created = await staff_client.post(base, json=_item(team_id))
    url = f"{base}/{created.json()['id']}"

    resp = await staff_client.patch(url, json={"status": "approved", **entry})

    assert resp.status_code == code, resp.text
    assert await _item_progress(seed_engine, team_id) == progress


async def test_off_card_submission_is_refused(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, team_id = await seed_team(seed_engine, [])

    resp = await staff_client.post(
        f"/frenzy/events/{event_id}/submissions",
        json=_item(team_id, item_name="Draconic visage"),
    )

    assert resp.status_code == 422
    assert resp.json()["detail"] == "The item is not on that source."
    async with AsyncSession(seed_engine) as session:
        assert (await session.execute(select(FrenzySubmission))).first() is None

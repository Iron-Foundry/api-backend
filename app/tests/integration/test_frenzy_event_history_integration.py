"""The event-wide points history names the player of each step."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzySubmission
from app.tests.integration._frenzy_clansocket_seed import seed_team

pytestmark = pytest.mark.integration

FIRST = datetime(2026, 12, 11, 17, 0, tzinfo=UTC)
HEAD = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Vorkath's head"}


def _approved(event_id: int, team_id: int, rsn: str, at: datetime) -> FrenzySubmission:
    return FrenzySubmission(
        event_id=event_id,
        team_id=team_id,
        discord_user_id=900_001,
        player_rsn=rsn,
        source="web",
        submission_type="item",
        payload=HEAD,
        status="approved",
        submitted_at=at,
        created_at=at,
    )


async def test_history_step_names_its_player(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, team_id = await seed_team(seed_engine, [])
    async with AsyncSession(seed_engine) as session:
        session.add_all(
            [
                _approved(event_id, team_id, "Iron Ada", FIRST),
                _approved(event_id, team_id, "Iron Bo", FIRST + timedelta(hours=1)),
            ]
        )
        await session.commit()

    resp = await anon_client.get("/frenzy/active/history")

    assert resp.status_code == 200, resp.text
    series = resp.json()["teams"][0]["series"]
    assert [p["player_rsn"] for p in series] == ["Iron Ada", "Iron Bo"]

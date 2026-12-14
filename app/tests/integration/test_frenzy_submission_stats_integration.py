"""The public standings count the event's submissions by outcome."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzySubmission
from app.tests.integration._frenzy_clansocket_seed import seed_team

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
OUTCOMES = [
    ("approved", True),
    ("approved", True),
    ("approved", False),
    ("rejected", False),
    ("rejected", True),
    ("pending", False),
]


def _submission(
    event_id: int, team_id: int, status: str, auto: bool
) -> FrenzySubmission:
    return FrenzySubmission(
        event_id=event_id,
        team_id=team_id,
        discord_user_id=900_001,
        player_rsn="Iron Ada",
        source="clansocket" if auto else "web",
        submission_type="item",
        payload={
            "tier": "Tier 1",
            "source_name": "Vorkath",
            "item_name": "Vorkath's head",
        },
        status=status,
        auto_approved=auto,
        submitted_at=NOW,
        created_at=NOW,
    )


async def test_active_event_counts_submissions_by_outcome(
    client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, team_id = await seed_team(seed_engine, ["clansocket"])
    async with AsyncSession(seed_engine) as session:
        session.add_all([_submission(event_id, team_id, s, a) for s, a in OUTCOMES])
        await session.commit()

    stats = (await client.get("/frenzy/active")).json()["submission_stats"]

    assert stats == {
        "total": 6,
        "rejected": 2,
        "auto_accepted": 2,
        "manual_accepted": 1,
    }

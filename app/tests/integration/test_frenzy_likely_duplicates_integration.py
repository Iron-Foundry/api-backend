"""The staff filter for manual submissions sent while ClanSocket held the drop."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzySubmission
from app.tests.integration._frenzy_clansocket_seed import seed_team

pytestmark = pytest.mark.integration

DROP_AT = datetime(2026, 12, 11, 17, 0, tzinfo=UTC)
HEAD = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Vorkath's head"}


def _submission(
    event_id: int, team_id: int, source: str, created_at: datetime
) -> FrenzySubmission:
    return FrenzySubmission(
        event_id=event_id,
        team_id=team_id,
        discord_user_id=900_001,
        player_rsn="Iron Ada",
        source=source,
        submission_type="item",
        payload=HEAD,
        status="approved" if source == "clansocket" else "pending",
        submitted_at=DROP_AT if source == "clansocket" else created_at,
        created_at=created_at,
    )


@pytest.mark.parametrize(
    ("clansocket_after", "web_after", "listed"),
    [
        (timedelta(hours=2), timedelta(minutes=30), True),
        (timedelta(hours=2), timedelta(hours=5), False),
        (timedelta(minutes=1), timedelta(minutes=30), False),
    ],
    ids=["sent-during-hold", "sent-after-hold", "no-hold"],
)
async def test_likely_duplicate_needs_a_held_drop(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    clansocket_after: timedelta,
    web_after: timedelta,
    listed: bool,
) -> None:
    event_id, team_id = await seed_team(seed_engine, ["clansocket"])
    async with AsyncSession(seed_engine) as session:
        session.add_all(
            [
                _submission(
                    event_id, team_id, "clansocket", DROP_AT + clansocket_after
                ),
                _submission(event_id, team_id, "web", DROP_AT + web_after),
            ]
        )
        await session.commit()

    resp = await staff_client.get(
        f"/frenzy/events/{event_id}/submissions", params={"likely_duplicate": "true"}
    )

    assert resp.status_code == 200, resp.text
    sources = [s["source"] for s in resp.json()["submissions"]]
    assert sources == (["web"] if listed else [])

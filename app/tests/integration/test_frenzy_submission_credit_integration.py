"""Staff move the credit of a submission to a signup on the same team."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzySignup, FrenzySubmission, FrenzyTeam
from app.tests.integration._frenzy_clansocket_seed import seed_team

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
HEAD = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Vorkath's head"}


async def _seed(engine: AsyncEngine) -> tuple[int, int, dict[str, int]]:
    """Bo's submission, with signups Iron Ada (Bo's team) and Iron Cy (another team)."""
    event_id, team_id = await seed_team(engine, [], player_id=900_001)
    async with AsyncSession(engine) as session:
        other = FrenzyTeam(
            event_id=event_id, name="Forge", slug="forge", updated_at=NOW
        )
        session.add(other)
        await session.flush()
        cy = FrenzySignup(
            event_id=event_id,
            discord_user_id=900_003,
            rsn="Iron Cy",
            team_id=other.id,
            signed_up_at=NOW,
        )
        sub = FrenzySubmission(
            event_id=event_id,
            team_id=team_id,
            discord_user_id=900_002,
            player_rsn="Iron Bo",
            source="web",
            submission_type="item",
            payload=HEAD,
            status="approved",
            submitted_at=NOW,
            created_at=NOW,
        )
        session.add_all([cy, sub])
        await session.flush()
        ada = await session.scalar(
            select(FrenzySignup.id).where(FrenzySignup.rsn == "Iron Ada")
        )
        assert ada is not None
        ids = (event_id, sub.id, {"Iron Ada": ada, "Iron Cy": cy.id})
        await session.commit()
    return ids


@pytest.mark.parametrize(
    ("target", "status", "credited"),
    [("Iron Ada", 200, ("Iron Ada", 900_001)), ("Iron Cy", 422, ("Iron Bo", 900_002))],
)
async def test_credit_moves_only_within_the_team(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    target: str,
    status: int,
    credited: tuple[str, int],
) -> None:
    event_id, sub_id, signups = await _seed(seed_engine)

    resp = await staff_client.put(
        f"/frenzy/events/{event_id}/submissions/{sub_id}/credit",
        json={"signup_id": signups[target]},
    )

    assert resp.status_code == status, resp.text
    async with AsyncSession(seed_engine) as session:
        sub = await session.get(FrenzySubmission, sub_id)
    assert sub is not None
    assert (sub.player_rsn, sub.discord_user_id) == credited
    assert sub.status == "approved"

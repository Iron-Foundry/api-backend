"""ClanSocket drops land as frenzy submissions, against the real database."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import (
    FrenzyEvent,
    FrenzySignup,
    FrenzySubmission,
    FrenzyTeam,
    FrenzyTemplate,
)
from app.tests._clansocket_shapes import identity_frame, loot_frame, signed_request

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skip(
        reason="the ClanSocket batch route is unmounted until FRZ-4 resumes"
    ),
]

URL = "/frenzy/clansocket/batches"
TIERS = {
    "Tier 1": {
        "order": 0,
        "sources": [
            {"name": "Vorkath", "items": [{"name": "Vorkath's head"}]},
            {"name": "Zulrah", "items": [{"name": "Tanzanite fang"}]},
        ],
    }
}
DROP = loot_frame(
    "Vorkath",
    [
        (21907, "Vorkath's head", 1),
        (12922, "Tanzanite fang", 1),
        (21880, "Wrath rune", 60),
    ],
)


async def _seed(engine: AsyncEngine, trusted: list[str]) -> int:
    """An active event with one team that holds the signup `Iron Ada`."""
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session:
        template = FrenzyTemplate(
            name="Seeded", tiers=TIERS, created_at=now, updated_at=now
        )
        session.add(template)
        await session.flush()
        event = FrenzyEvent(
            name="Winter Frenzy",
            template_id=template.id,
            trusted_sources=trusted,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        session.add(event)
        await session.flush()
        team = FrenzyTeam(event_id=event.id, name="Anvil", slug="anvil", updated_at=now)
        session.add(team)
        await session.flush()
        session.add(
            FrenzySignup(
                event_id=event.id,
                discord_user_id=900_001,
                rsn="Iron Ada",
                team_id=team.id,
                signed_up_at=now,
            )
        )
        team_id = team.id
        await session.commit()
    return team_id


async def _statuses(engine: AsyncEngine) -> dict[str, str]:
    async with AsyncSession(engine) as session:
        rows = await session.execute(select(FrenzySubmission))
        return {s.payload["item_name"]: s.status for s in rows.scalars()}


@pytest.mark.parametrize(
    ("trusted", "head_status"), [(["clansocket"], "approved"), ([], "pending")]
)
async def test_drop_lands_for_the_players_team(
    anon_client: AsyncClient,
    seed_engine: AsyncEngine,
    trusted: list[str],
    head_status: str,
) -> None:
    team_id = await _seed(seed_engine, trusted)
    body, headers = signed_request([identity_frame("iron ada"), DROP], "d-1")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.json() == {"duplicate": False, "submissions": 2}, resp.text
    statuses = await _statuses(seed_engine)
    assert statuses == {"Vorkath's head": head_status, "Tanzanite fang": "pending"}
    async with AsyncSession(seed_engine) as session:
        team = await session.get(FrenzyTeam, team_id)
        assert team is not None
        approved = {"Tier 1.Vorkath.Vorkath's head": 1} if trusted else {}
        assert team.item_progress == approved


async def test_retried_delivery_adds_nothing(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await _seed(seed_engine, ["clansocket"])
    body, headers = signed_request([identity_frame("Iron Ada"), DROP], "d-2")
    assert (await anon_client.post(URL, content=body, headers=headers)).is_success

    retry_body, retry_headers = signed_request(
        [identity_frame("Iron Ada"), DROP], "d-2"
    )
    resp = await anon_client.post(URL, content=retry_body, headers=retry_headers)

    assert resp.json() == {"duplicate": True, "submissions": 0}, resp.text
    assert len(await _statuses(seed_engine)) == 2

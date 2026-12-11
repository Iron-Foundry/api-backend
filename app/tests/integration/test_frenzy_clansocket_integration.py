"""ClanSocket drops land as frenzy submissions, against the real database."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzyDiscordEvent, FrenzySubmission, FrenzyTeam
from app.tests._clansocket_shapes import identity_frame, signed_request
from app.tests.integration._frenzy_clansocket_seed import DROP, URL, seed_team
from app.tests.integration._frenzy_discord_seed import listening, next_command

pytestmark = pytest.mark.integration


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
    _, team_id = await seed_team(seed_engine, trusted)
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
    await seed_team(seed_engine, ["clansocket"])
    body, headers = signed_request([identity_frame("Iron Ada"), DROP], "d-2")
    assert (await anon_client.post(URL, content=body, headers=headers)).is_success

    retry_body, retry_headers = signed_request(
        [identity_frame("Iron Ada"), DROP], "d-2"
    )
    resp = await anon_client.post(URL, content=retry_body, headers=retry_headers)

    assert resp.json() == {"duplicate": True, "submissions": 0}, resp.text
    assert len(await _statuses(seed_engine)) == 2


@pytest.mark.xdist_group("valkey_pubsub")
async def test_drop_redraws_the_discord_standings(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    event_id, _ = await seed_team(seed_engine, ["clansocket"])
    async with AsyncSession(seed_engine) as session:
        session.add(
            FrenzyDiscordEvent(
                event_id=event_id,
                category_id=1,
                standings_channel_id=2,
                updated_at=datetime.now(UTC),
            )
        )
        await session.commit()
    body, headers = signed_request([identity_frame("Iron Ada"), DROP], "d-3")

    async with listening() as pubsub:
        resp = await anon_client.post(URL, content=body, headers=headers)
        assert resp.is_success, resp.text
        command = await next_command(pubsub)

    assert (command["action"], command["event_id"]) == ("standings", str(event_id))
    assert [t["name"] for t in command["teams"]] == ["Anvil"]

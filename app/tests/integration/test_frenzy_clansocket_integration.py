"""ClanSocket drops land as frenzy submissions, against the real database."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import (
    ClansocketHeldLoot,
    FrenzyDiscordEvent,
    FrenzySubmission,
    FrenzyTeam,
)
from app.tests._clansocket_shapes import identity_frame, signed_request
from app.tests.integration._frenzy_clansocket_seed import (
    DROP,
    OFF_CARD,
    URL,
    seed_team,
)
from app.tests.integration._frenzy_discord_seed import listening, next_command

pytestmark = pytest.mark.integration


async def _statuses(engine: AsyncEngine) -> dict[str, str]:
    async with AsyncSession(engine) as session:
        rows = await session.execute(select(FrenzySubmission))
        return {s.payload["item_name"]: s.status for s in rows.scalars()}


@pytest.mark.parametrize(
    ("trusted", "status"), [(["clansocket"], "approved"), ([], "pending")]
)
async def test_drop_lands_for_the_players_team(
    anon_client: AsyncClient,
    seed_engine: AsyncEngine,
    trusted: list[str],
    status: str,
) -> None:
    _, team_id = await seed_team(seed_engine, trusted)
    body, headers = signed_request([identity_frame("iron ada"), DROP], "d-1")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.json() == {"duplicate": False, "submissions": 2, "chat_lines": 0}, (
        resp.text
    )
    statuses = await _statuses(seed_engine)
    assert statuses == {"Vorkath's head": status, "Tanzanite fang": status}
    async with AsyncSession(seed_engine) as session:
        team = await session.get(FrenzyTeam, team_id)
        assert team is not None
        approved = {
            "Tier 1.Vorkath.Vorkath's head": 1,
            "Tier 1.Zulrah.Tanzanite fang": 1,
        }
        assert team.item_progress == (approved if trusted else {})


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

    assert resp.json() == {"duplicate": True, "submissions": 0, "chat_lines": 0}, (
        resp.text
    )
    assert len(await _statuses(seed_engine)) == 2


async def _held_count(engine: AsyncEngine) -> int:
    async with AsyncSession(engine) as session:
        rows = await session.execute(select(func.count(ClansocketHeldLoot.id)))
        return rows.scalar_one()


@pytest.mark.parametrize(("frame", "held"), [(DROP, 1), (OFF_CARD, 0)])
async def test_unnamed_card_loot_is_held(
    anon_client: AsyncClient,
    seed_engine: AsyncEngine,
    frame: dict[str, Any],
    held: int,
) -> None:
    await seed_team(seed_engine, ["clansocket"])
    body, headers = signed_request([frame], "d-4")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.json() == {"duplicate": False, "submissions": 0, "chat_lines": 0}, (
        resp.text
    )
    assert await _held_count(seed_engine) == held


async def test_held_loot_scores_on_identity(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await seed_team(seed_engine, ["clansocket"])
    body, headers = signed_request([DROP], "d-5")
    assert (await anon_client.post(URL, content=body, headers=headers)).is_success
    body, headers = signed_request([identity_frame("Iron Ada")], "d-6")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.json() == {"duplicate": False, "submissions": 2, "chat_lines": 0}, (
        resp.text
    )
    statuses = await _statuses(seed_engine)
    assert statuses == {"Vorkath's head": "approved", "Tanzanite fang": "approved"}
    assert await _held_count(seed_engine) == 0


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

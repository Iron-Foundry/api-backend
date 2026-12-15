"""A team's feed lines go to the bot for its drops channel, on real Valkey pubsub."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzyDiscordTeam
from app.tests.integration._frenzy_clansocket_seed import seed_team
from app.tests.integration._frenzy_discord_seed import (
    FIXTURES,
    fixture,
    listening,
    next_command,
)

pytestmark = [
    pytest.mark.integration,
    pytest.mark.xdist_group("valkey_pubsub"),
    pytest.mark.skipif(not FIXTURES.exists(), reason="root fixtures/ not present"),
]

HEAD = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Vorkath's head"}


async def test_new_submission_posts_to_team_drops(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    expected = fixture()["feed_command"]
    event_id, team_id = await seed_team(seed_engine, [])
    async with AsyncSession(seed_engine) as session:
        session.add(
            FrenzyDiscordTeam(
                team_id=team_id,
                drops_channel_id=int(expected["channel_id"]),
                updated_at=datetime.now(UTC),
            )
        )
        await session.commit()

    async with listening() as pubsub:
        created = await staff_client.post(
            f"/frenzy/events/{event_id}/submissions",
            json={
                "discord_user_id": 900_001,
                "player_rsn": "Iron Ada",
                "source": "web",
                "submission_type": "item",
                "payload": {"team_id": team_id, **HEAD},
            },
        )
        assert created.status_code == 201, created.text
        command = await next_command(pubsub)

    assert command == {
        **expected,
        "event_id": str(event_id),
        "messages": ["**Sent** · Iron Ada (Anvil) · **Vorkath's head** from Vorkath"],
    }

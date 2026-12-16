"""ClanSocket clan chat reaches the clan feed and the Discord relay, on the real stores."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from valkey.asyncio import Valkey

from app.db.models import Event, User
from app.services.dispatcher import STREAM_KEY
from app.tests._clansocket_chat_shapes import (
    chat_frame,
    loot_line,
    roster_frame,
    seasonal_identity,
)
from app.tests._clansocket_shapes import signed_request

pytestmark = pytest.mark.integration

URL = "/clansocket/batches"
KEY = "clansocket-chat-key"


async def _seed_trackscape_key(engine: AsyncEngine) -> None:
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session:
        session.add(
            User(
                discord_user_id=900_777,
                discord_username="trackscape-tester",
                guild_id=555_000,
                api_key=KEY,
                key_is_active=True,
                created_at=now,
                updated_at=now,
            )
        )
        await session.commit()


async def _send_trackscape(client: AsyncClient, text: str) -> None:
    line = {
        "clan_name": "Iron Foundry",
        "sender": "Iron Foundry",
        "message": f"<img=22> {text}",
        "rank": "",
    }
    resp = await client.post(
        "/ccingest", json=[line], headers={"verification-code": KEY}
    )
    assert resp.is_success, resp.text


async def _send_clansocket(client: AsyncClient, frames: list[dict[str, Any]]) -> Any:
    body, headers = signed_request(frames, f"d-{len(frames)}-{frames[-1]['id']}")
    resp = await client.post(URL, content=body, headers=headers)
    assert resp.is_success, resp.text
    return resp.json()


async def _loot_rows(engine: AsyncEngine) -> list[Event]:
    async with AsyncSession(engine) as session:
        return list(
            (await session.scalars(select(Event).where(Event.type == "loot"))).all()
        )


@pytest.mark.parametrize(
    ("trackscape_first", "item"),
    [(True, "Dragon warhammer"), (False, "Dragon pickaxe")],
    ids=["ts-first", "cs-first"],
)
async def test_broadcast_from_both_sources_stores_once(
    anon_client: AsyncClient,
    seed_engine: AsyncEngine,
    trackscape_first: bool,
    item: str,
) -> None:
    await _seed_trackscape_key(seed_engine)
    text = loot_line(item)
    broadcast = [chat_frame("BROADCAST", text)]

    if trackscape_first:
        await _send_trackscape(anon_client, text)
        await _send_clansocket(anon_client, broadcast)
    else:
        await _send_clansocket(anon_client, broadcast)
        await _send_trackscape(anon_client, text)

    assert len(await _loot_rows(seed_engine)) == 1


async def test_member_line_carries_roster_rank(anon_client: AsyncClient) -> None:
    frames = [
        roster_frame([("Iron\xa0Ada", "Sapphire")]),
        chat_frame("MESSAGE", "anyone up for cox", sender="Iron Ada"),
    ]

    answer = await _send_clansocket(anon_client, frames)

    valkey = Valkey.from_url(os.environ["VALKEY_URI"])
    try:
        [(_id, entry)] = await valkey.xrevrange(STREAM_KEY, count=1)
    finally:
        await valkey.aclose()
    data = json.loads(entry[b"data"])
    assert answer["chat_lines"] == 1
    assert (entry[b"type"], data["player_name"], data["rank"]) == (
        b"chat",
        "Iron Ada",
        "Sapphire",
    )


@pytest.mark.parametrize(
    ("world", "item", "league"),
    [(330, "Abyssal whip", True), (302, "Abyssal dagger", False)],
)
async def test_league_world_comes_from_identity(
    anon_client: AsyncClient,
    seed_engine: AsyncEngine,
    world: int,
    item: str,
    league: bool,
) -> None:
    line = chat_frame("BROADCAST", loot_line(item), world=world)
    frames = [seasonal_identity(330), line]

    await _send_clansocket(anon_client, frames)

    [row] = await _loot_rows(seed_engine)
    assert row.is_league_world is league

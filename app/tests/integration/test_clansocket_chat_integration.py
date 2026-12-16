"""ClanSocket clan chat reaches the clan feed and the Discord relay, on the real stores."""

from __future__ import annotations

import json
import os
from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from valkey.asyncio import Valkey

from app.db.models import Event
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


async def _send_clansocket(
    client: AsyncClient, frames: list[dict[str, Any]], delivery: str = ""
) -> Any:
    delivery = delivery or f"d-{len(frames)}-{frames[-1]['id']}"
    body, headers = signed_request(frames, delivery)
    resp = await client.post(URL, content=body, headers=headers)
    assert resp.is_success, resp.text
    return resp.json()


async def _loot_rows(engine: AsyncEngine) -> list[Event]:
    async with AsyncSession(engine) as session:
        return list(
            (await session.scalars(select(Event).where(Event.type == "loot"))).all()
        )


async def test_broadcast_from_two_members_stores_once(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    broadcast = [chat_frame("BROADCAST", loot_line("Dragon warhammer"))]

    await _send_clansocket(anon_client, broadcast, "d-member-1")
    await _send_clansocket(anon_client, broadcast, "d-member-2")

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


async def test_broadcast_variable_tags_resolve(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    text = (
        "Else Caller received a drop: Eclipse Moon tassets<int_0=2354717> "
        "(<int_0:spacer> coins) from the Moons of Peril."
    )

    await _send_clansocket(anon_client, [chat_frame("BROADCAST", text)])

    [row] = await _loot_rows(seed_engine)
    assert (row.data["item_name"], row.data["coin_value"], row.raw_message) == (
        "Eclipse Moon tassets",
        2_354_717,
        "Else Caller received a drop: Eclipse Moon tassets (2,354,717 coins)"
        " from the Moons of Peril.",
    )

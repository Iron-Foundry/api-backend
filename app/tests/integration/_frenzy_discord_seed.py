"""Helpers for the frenzy Discord seam tests: the fixture, a pubsub reader, seeds."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine
from valkey.asyncio import Valkey

from app.tests.integration._frenzy_draft_seed import seed_event
from app.tests.integration._frenzy_signup_seed import draw

FIXTURES = Path(__file__).resolve().parents[4] / "fixtures"
KEY = "frenzy-discord-key"


def fixture() -> dict[str, Any]:
    return json.loads((FIXTURES / "frenzy_discord.json").read_text())


@asynccontextmanager
async def listening() -> AsyncGenerator[Any]:
    """A pubsub reader on the frenzy Discord channel, subscribed before it yields."""
    valkey = Valkey.from_url(os.environ["VALKEY_URI"])
    try:
        async with valkey.pubsub() as pubsub:
            await pubsub.subscribe(fixture()["channel"])
            await pubsub.get_message(timeout=5)
            yield pubsub
    finally:
        await valkey.aclose()


async def next_command(pubsub: Any, action: str | None = None) -> dict[str, Any]:
    """The next command published, or the next one of `action` when it is set."""
    async with asyncio.timeout(10):
        while True:
            message = await pubsub.get_message(timeout=1)
            if message and message["type"] == "message":
                command = json.loads(message["data"])
                if action is None or command.get("action") == action:
                    return command


async def drawn_event(
    staff: AsyncClient, engine: AsyncEngine
) -> tuple[int, list[dict[str, Any]]]:
    """An event with a drawn draft; returns its id and its two teams."""
    event_id, ids = await seed_event(engine)
    await draw(staff, event_id, ids)
    detail = (await staff.get(f"/frenzy/events/{event_id}")).json()
    return event_id, detail["teams"]


async def provision(
    staff: AsyncClient, event_id: int, teams: list[dict[str, Any]]
) -> None:
    """Report the fixture's ids as the bot does, team category ids 7 and 8."""
    template = fixture()["result"]
    result = {
        **template,
        "teams": [
            {**template["teams"][0], "team_id": t["id"], "category_id": 7 + i}
            for i, t in enumerate(teams)
        ],
    }
    resp = await staff.post(
        f"/frenzy/events/{event_id}/discord/result",
        json=result,
        headers={"verification-code": KEY},
    )
    assert resp.status_code == 204, resp.text

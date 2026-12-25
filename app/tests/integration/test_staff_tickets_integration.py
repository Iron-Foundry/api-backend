"""The staff ticket list: transcript search, and the bot as the closer of a ticket."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import Ticket, Transcript, User

pytestmark = pytest.mark.integration

_BOT, _HELPER, _LEFT, _CREATOR = 9001, 9002, 9003, 9004


def _entry(author: int, content: str, *, is_bot: bool = False) -> dict[str, Any]:
    return {
        "author_id": author,
        "author_display_name": "Iron Foundry" if is_bot else "someone",
        "author_avatar_url": "https://cdn.discordapp.com/embed/avatars/1.png",
        "author_is_bot": is_bot,
        "content": content,
        "timestamp": "2026-12-01T10:00:00+00:00",
    }


def _ticket(ticket_id: int, closed_by: int, ticket_type: str = "general") -> Ticket:
    now = datetime.now(UTC)
    return Ticket(
        ticket_id=ticket_id,
        guild_id=1,
        ticket_type=ticket_type,
        status="closed",
        created_at=now,
        closed_at=now,
        creator_id=_CREATOR,
        creator_name="maker",
        participants=[_HELPER],
        closed_by_id=closed_by,
    )


async def _seed(engine: AsyncEngine) -> None:
    now = datetime.now(UTC)
    opened = _entry(_BOT, "", is_bot=True)
    async with AsyncSession(engine) as session:
        session.add_all(
            User(
                discord_user_id=one,
                discord_username=name,
                created_at=now,
                updated_at=now,
            )
            for one, name in ((_HELPER, "helper"), (_CREATOR, "maker"))
        )
        session.add_all(
            [
                _ticket(501, _BOT),
                _ticket(502, _LEFT),
                _ticket(503, _HELPER, "join_cc"),
                Transcript(
                    ticket_id=501,
                    entries={
                        "entries": [opened, _entry(_CREATOR, "My Fire Cape died")]
                    },
                ),
                Transcript(ticket_id=502, entries=[_entry(_LEFT, "100% done")]),
            ]
        )
        await session.commit()


@pytest.mark.parametrize(
    ("search", "found"),
    [
        ("fire cape", [501]),
        ("100%", [502]),
        ("1%0", []),
        ("join cc", [503]),
        ("502", [502]),
        ("MAKER", [503, 502, 501]),
        ("someone", []),
    ],
)
async def test_search_finds_transcript_words(
    staff_client: AsyncClient, seed_engine: AsyncEngine, search: str, found: list[int]
) -> None:
    await _seed(seed_engine)
    resp = await staff_client.get("/staff/tickets", params={"search": search})
    assert resp.status_code == 200, resp.text
    assert [one["ticket_id"] for one in resp.json()] == found


async def test_bot_closer_is_named_and_marked(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await _seed(seed_engine)
    tickets = (await staff_client.get("/staff/tickets")).json()
    closers = {one["ticket_id"]: one["closed_by"] for one in tickets}
    assert (closers[501]["display_name"], closers[501]["is_bot"]) == (
        "Iron Foundry",
        True,
    )
    assert (closers[502]["display_name"], closers[502]["is_bot"]) == (str(_LEFT), False)
    assert (closers[503]["display_name"], closers[503]["is_bot"]) == ("helper", False)

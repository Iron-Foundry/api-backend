"""The frenzy Community Votes against the real database: cast, move, read live, withdraw, refuse."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzySignup, FrenzyVote
from app.tests.conftest import TEST_USER
from app.tests.integration._frenzy_clansocket_seed import seed_team

pytestmark = pytest.mark.integration

PLAYER = int(TEST_USER["sub"])
OTHER = 900_009
URL = "/frenzy/active/votes"


async def _seed(engine: AsyncEngine, voter: int) -> int:
    """An active event whose signups are Iron Ada (the `voter`), Iron Bo and Iron Cy."""
    event_id, team_id = await seed_team(engine, [], voter)
    async with AsyncSession(engine) as session:
        now = datetime.now(UTC)
        for n, rsn in enumerate(("Iron Bo", "Iron Cy"), start=1):
            session.add(
                FrenzySignup(
                    event_id=event_id,
                    discord_user_id=OTHER + n,
                    rsn=rsn,
                    team_id=team_id,
                    signed_up_at=now,
                )
            )
        await session.commit()
    return event_id


def _counts(body: dict[str, Any], category: str) -> list[dict[str, Any]]:
    return next(c["counts"] for c in body["categories"] if c["category"] == category)


async def test_vote_moves_and_withdraws(
    client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    await _seed(seed_engine, PLAYER)

    first = await client.put(f"{URL}/luckiest_spoon", json={"rsn": "iron bo"})
    moved = await client.put(f"{URL}/luckiest_spoon", json={"rsn": "Iron Cy"})
    body = (await client.get(URL)).json()
    gone = await client.delete(f"{URL}/luckiest_spoon")
    after = (await client.get(URL)).json()

    assert (first.status_code, moved.status_code, gone.status_code) == (204, 204, 204)
    assert _counts(body, "luckiest_spoon") == [{"rsn": "Iron Cy", "votes": 1}]
    assert (body["voter_rsn"], body["mine"]) == (
        "Iron Ada",
        {"luckiest_spoon": "Iron Cy"},
    )
    assert (_counts(after, "luckiest_spoon"), after["mine"]) == ([], {})


@pytest.mark.parametrize(
    ("signup_owner", "path", "rsn", "status"),
    [
        (PLAYER, "luckiest_spoon", "Iron Ada", 422),
        (PLAYER, "luckiest_spoon", "Iron Zed", 422),
        (OTHER, "best_vibe", "Iron Bo", 403),
        (PLAYER, "most_lucky", "Iron Bo", 422),
    ],
)
async def test_bad_vote_is_refused(
    client: AsyncClient,
    seed_engine: AsyncEngine,
    signup_owner: int,
    path: str,
    rsn: str,
    status: int,
) -> None:
    await _seed(seed_engine, signup_owner)

    resp = await client.put(f"{URL}/{path}", json={"rsn": rsn})

    assert resp.status_code == status, resp.text
    assert all(not c["counts"] for c in (await client.get(URL)).json()["categories"])


async def test_visitor_reads_counts_only(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    # One app serves both test clients and the last fixture sets its auth, so a visitor
    # test seeds its vote in the database and uses the anonymous client alone.
    event_id = await _seed(seed_engine, PLAYER)
    async with AsyncSession(seed_engine) as session:
        session.add(
            FrenzyVote(
                event_id=event_id,
                category="hardest_grinder",
                voter_discord_id=PLAYER,
                nominee_rsn="Iron Bo",
            )
        )
        await session.commit()

    body = (await anon_client.get(URL)).json()

    assert _counts(body, "hardest_grinder") == [{"rsn": "Iron Bo", "votes": 1}]
    assert (body["voter_rsn"], body["mine"]) == (None, {})
    assert (
        await anon_client.put(f"{URL}/best_vibe", json={"rsn": "Iron Bo"})
    ).status_code == 401

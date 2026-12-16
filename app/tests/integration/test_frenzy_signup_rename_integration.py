"""A renamed player keeps their frenzy signup, against the real database."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import ClansocketAccount, FrenzyEvent, FrenzySignup, FrenzyTeam
from app.routers.frenzy._signup_renames import rename_signups
from app.services.rsn_cascade import cascade_rsn_change
from app.tests._clansocket_shapes import (
    ACCOUNT_HASH,
    loot_frame,
    member,
    signed_request,
)
from app.tests.integration._frenzy_clansocket_seed import DROP, URL, seed_team
from app.tests.integration._frenzy_signup_seed import add_member

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("_truncate")]

NEW_RSN = "Ada Reborn"


async def _seed_known_hash(engine: AsyncEngine) -> None:
    async with AsyncSession(engine) as session:
        session.add(
            ClansocketAccount(
                account_hash=ACCOUNT_HASH, rsn="Iron Ada", seen_at=datetime.now(UTC)
            )
        )
        await session.commit()


async def _roster(engine: AsyncEngine, team_id: int) -> tuple[str, list[str]]:
    async with AsyncSession(engine) as session:
        signup = (await session.execute(select(FrenzySignup))).scalar_one()
        team = await session.get(FrenzyTeam, team_id)
        assert team is not None
        return signup.rsn, list(team.participants or [])


async def test_new_name_on_drop_keeps_signup(
    anon_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    _, team_id = await seed_team(seed_engine, ["clansocket"])
    await _seed_known_hash(seed_engine)
    renamed = loot_frame(DROP["data"]["source"], [(21907, "Vorkath's head", 1)])
    renamed["member"] = member(NEW_RSN)
    body, headers = signed_request([renamed], "d-renamed")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.json() == {"duplicate": False, "submissions": 1, "chat_lines": 0}, (
        resp.text
    )
    assert await _roster(seed_engine, team_id) == (NEW_RSN, [NEW_RSN])


async def test_wom_rename_moves_signup(seed_engine: AsyncEngine) -> None:
    _, team_id = await seed_team(seed_engine, ["clansocket"])
    await add_member(seed_engine, 900_001, ["Iron Ada"])

    async with AsyncSession(seed_engine) as session:
        await cascade_rsn_change(session, "Iron Ada", NEW_RSN)

    assert await _roster(seed_engine, team_id) == (NEW_RSN, [NEW_RSN])


async def _take_new_name(session: AsyncSession, event_id: int) -> None:
    session.add(
        FrenzySignup(
            event_id=event_id,
            discord_user_id=900_002,
            rsn=NEW_RSN.upper(),
            signed_up_at=datetime.now(UTC),
        )
    )


async def _end_event(session: AsyncSession, event_id: int) -> None:
    event = await session.get(FrenzyEvent, event_id)
    assert event is not None
    event.is_active = False


@pytest.mark.parametrize(
    "block", [_take_new_name, _end_event], ids=["name-taken", "event-ended"]
)
async def test_rename_skips_taken_or_ended(
    seed_engine: AsyncEngine,
    block: Callable[[AsyncSession, int], Awaitable[None]],
) -> None:
    event_id, _ = await seed_team(seed_engine, ["clansocket"])
    async with AsyncSession(seed_engine) as session:
        await block(session, event_id)
        await session.commit()

    async with AsyncSession(seed_engine) as session:
        await rename_signups(session, {"Iron Ada": NEW_RSN})
        await session.commit()

    async with AsyncSession(seed_engine) as session:
        kept = await session.execute(
            select(FrenzySignup.rsn).where(FrenzySignup.discord_user_id == 900_001)
        )
        assert kept.scalar_one() == "Iron Ada"


async def test_two_renames_onto_one_name(seed_engine: AsyncEngine) -> None:
    event_id, _ = await seed_team(seed_engine, ["clansocket"])
    async with AsyncSession(seed_engine) as session:
        session.add(
            FrenzySignup(
                event_id=event_id,
                discord_user_id=900_002,
                rsn="Iron Bob",
                signed_up_at=datetime.now(UTC),
            )
        )
        await session.commit()

    async with AsyncSession(seed_engine) as session:
        await rename_signups(session, {"Iron Ada": NEW_RSN, "Iron Bob": NEW_RSN})
        await session.commit()

    async with AsyncSession(seed_engine) as session:
        names = await session.execute(select(FrenzySignup.rsn))
        assert list(names.scalars()).count(NEW_RSN) == 1

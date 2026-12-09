"""Seed members and draft stages for the frenzy staff signup tests."""

from __future__ import annotations

from datetime import UTC, datetime

from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzySignup, User, UserAccount


async def add_member(
    engine: AsyncEngine, discord_user_id: int, rsns: list[str]
) -> list[int]:
    """A user with linked accounts, the first one primary; returns the account ids."""
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session:
        session.add(
            User(
                discord_user_id=discord_user_id,
                discord_username=f"user {discord_user_id}",
                created_at=now,
                updated_at=now,
            )
        )
        await session.flush()
        accounts = [
            UserAccount(
                discord_user_id=discord_user_id,
                rsn=rsn,
                is_primary=i == 0,
                created_at=now,
            )
            for i, rsn in enumerate(rsns)
        ]
        session.add_all(accounts)
        await session.flush()
        ids = [a.id for a in accounts]
        await session.commit()
    return ids


async def member_of(engine: AsyncEngine, signup_id: int) -> int:
    """The Discord user id of the signup."""
    async with AsyncSession(engine) as session:
        signup = await session.get(FrenzySignup, signup_id)
        assert signup is not None
        return signup.discord_user_id


async def draw(staff: AsyncClient, event_id: int, ids: dict[str, int]) -> str:
    """Set up Top Picks with one pick each and draw; returns the draft path."""
    draft = f"/frenzy/events/{event_id}/draft"
    setup = {
        "mode": "top_picks",
        "top_picks": 1,
        "captain_signup_ids": [ids["Cap A"], ids["Cap B"]],
    }
    assert (await staff.put(draft, json=setup)).status_code == 200
    assert (await staff.post(f"{draft}/draw")).status_code == 200
    return draft


async def complete(staff: AsyncClient, event_id: int, ids: dict[str, int]) -> str:
    """Draw, start and make both top picks, so the hand-out completes the draft."""
    draft = await draw(staff, event_id, ids)
    assert (await staff.post(f"{draft}/start")).status_code == 200
    for n, rsn in enumerate(["P1", "P2"], start=1):
        pick = {"signup_id": ids[rsn], "pick_number": n}
        assert (await staff.post(f"{draft}/picks", json=pick)).status_code == 200
    return draft

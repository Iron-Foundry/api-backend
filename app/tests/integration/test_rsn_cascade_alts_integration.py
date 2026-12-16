"""A rename moves only the renamed account's rows, never an alt's, on the real database."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import PlayerSnapshot, User, UserAccount
from app.services.rsn_cascade import cascade_rsn_change

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("_truncate")]

OWNER = 701_159_674_829_078_559


async def _seed(engine: AsyncEngine) -> None:
    """One member with a main and an alt, each with a stored player snapshot."""
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session:
        session.add(
            User(
                discord_user_id=OWNER,
                discord_username="owner",
                guild_id=555_000,
                created_at=now,
                updated_at=now,
            )
        )
        await session.flush()
        for rsn in ("Iron Ada", "Ada Alt"):
            session.add(UserAccount(discord_user_id=OWNER, rsn=rsn, created_at=now))
            session.add(PlayerSnapshot(rsn=rsn, fetched_at=now))
        await session.commit()


async def test_rename_leaves_alt_rows(seed_engine: AsyncEngine) -> None:
    await _seed(seed_engine)

    async with AsyncSession(seed_engine) as session:
        await cascade_rsn_change(session, "Iron Ada", "Ada")

    async with AsyncSession(seed_engine) as session:
        names = sorted((await session.scalars(select(PlayerSnapshot.rsn))).all())
        accounts = sorted((await session.scalars(select(UserAccount.rsn))).all())
    assert (names, accounts) == (["Ada", "Ada Alt"], ["Ada", "Ada Alt"])

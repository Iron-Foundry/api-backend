"""Held ClanSocket loot is released once, across workers, against the real database."""

from __future__ import annotations

from datetime import UTC, datetime

import anyio
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import ClansocketAccount, ClansocketHeldLoot
from app.routers.frenzy._clansocket_held import LootDrop, release_named
from app.tests._clansocket_shapes import ACCOUNT_HASH
from app.tests.integration._frenzy_clansocket_seed import DROP

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("_truncate")]

LOCK_WAIT = 0.5


async def _seed_held(engine: AsyncEngine) -> None:
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session:
        session.add(
            ClansocketAccount(account_hash=ACCOUNT_HASH, rsn="Iron Ada", seen_at=now)
        )
        session.add(
            ClansocketHeldLoot(
                account_hash=ACCOUNT_HASH,
                frame_id="evt-loot-1",
                loot=DROP["data"],
                received_at=now,
            )
        )
        await session.commit()


async def test_held_loot_released_once(seed_engine: AsyncEngine) -> None:
    await _seed_held(seed_engine)
    second: list[LootDrop] = []

    async def release_second() -> None:
        async with AsyncSession(seed_engine) as session:
            second.extend(await release_named(session))
            await session.commit()

    async with AsyncSession(seed_engine) as first_session:
        first = await release_named(first_session)
        async with anyio.create_task_group() as group:
            group.start_soon(release_second)
            await anyio.sleep(LOCK_WAIT)
            await first_session.commit()

    assert (len(first), len(second)) == (1, 0)

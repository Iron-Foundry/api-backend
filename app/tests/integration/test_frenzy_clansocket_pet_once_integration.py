"""One pet drop in a loot frame and a pet frame scores once; each new drop scores."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import anyio
import pytest
from httpx2 import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import ClansocketAccount, FrenzySubmission
from app.routers.frenzy._clansocket_batch import ClansocketBatch, signed_batch
from app.routers.frenzy._clansocket_intake import take_batch
from app.tests._clansocket_shapes import (
    ACCOUNT_HASH,
    loot_frame,
    pet_frame,
    signed_request,
)
from app.tests.integration._frenzy_clansocket_seed import URL, seed_team

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("_truncate")]

LOOT = loot_frame("Vorkath", [(21907, "Vorkath's head", 1)])
PET = pet_frame("Vorkath's head", "Vorkath")
LOCK_WAIT = 0.5


async def _seed(engine: AsyncEngine) -> None:
    await seed_team(engine, ["clansocket"])
    async with AsyncSession(engine) as session:
        session.add(
            ClansocketAccount(
                account_hash=ACCOUNT_HASH, rsn="Iron Ada", seen_at=datetime.now(UTC)
            )
        )
        await session.commit()


async def _stored(engine: AsyncEngine) -> int:
    async with AsyncSession(engine) as session:
        return (await session.scalar(select(func.count(FrenzySubmission.id)))) or 0


@pytest.mark.parametrize(
    ("batches", "stored"),
    [
        ([[LOOT, PET]], 1),
        ([[LOOT], [PET]], 1),
        ([[PET], [LOOT]], 1),
        ([[PET], [PET]], 2),
        ([[LOOT], [LOOT]], 2),
        ([[LOOT, PET], [PET], [LOOT]], 2),
    ],
    ids=[
        "same-batch",
        "loot-then-pet",
        "pet-then-loot",
        "pet-twice",
        "loot-twice",
        "two-drops-both-frames",
    ],
)
async def test_pet_frames_pair_one_to_one(
    anon_client: AsyncClient,
    seed_engine: AsyncEngine,
    batches: list[list[dict[str, Any]]],
    stored: int,
) -> None:
    await _seed(seed_engine)

    for n, frames in enumerate(batches):
        body, headers = signed_request(frames, f"d-{n}")
        resp = await anon_client.post(URL, content=body, headers=headers)
        assert resp.is_success, resp.text

    assert await _stored(seed_engine) == stored


def _batch(frames: list[dict[str, Any]]) -> ClansocketBatch:
    body, headers = signed_request(frames, "d-race")
    return signed_batch(body, headers)


async def test_racing_loot_and_pet_score_once(seed_engine: AsyncEngine) -> None:
    await _seed(seed_engine)
    now = datetime.now(UTC)

    async def take_pet() -> None:
        async with AsyncSession(seed_engine) as session:
            await take_batch(session, "d-pet", _batch([PET]), now)
            await session.commit()

    async with AsyncSession(seed_engine) as first:
        await take_batch(first, "d-loot", _batch([LOOT]), now)
        async with anyio.create_task_group() as group:
            group.start_soon(take_pet)
            await anyio.sleep(LOCK_WAIT)
            await first.commit()

    assert await _stored(seed_engine) == 1

"""A ClanSocket pet drop scores like loot, against the real database."""

from __future__ import annotations

import pytest
from httpx2 import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzySubmission
from app.tests._clansocket_shapes import identity_frame, pet_frame, signed_request
from app.tests.integration._frenzy_clansocket_seed import URL, seed_team

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("_truncate")]


@pytest.mark.parametrize(
    ("pet_name", "stored"),
    [("Vorkath's head", [("Vorkath's head", "approved")]), (None, [])],
    ids=["named-pet", "nameless-pet"],
)
async def test_pet_drop_scores_by_its_name(
    anon_client: AsyncClient,
    seed_engine: AsyncEngine,
    pet_name: str | None,
    stored: list[tuple[str, str]],
) -> None:
    await seed_team(seed_engine, ["clansocket"])
    frames = [identity_frame("Iron Ada"), pet_frame(pet_name, "Vorkath")]
    body, headers = signed_request(frames, "d-pet")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.is_success, resp.text
    async with AsyncSession(seed_engine) as session:
        rows = await session.execute(select(FrenzySubmission))
        assert [(s.payload["item_name"], s.status) for s in rows.scalars()] == stored

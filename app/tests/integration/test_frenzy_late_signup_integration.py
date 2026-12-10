"""A signup made after the frenzy draft completes, against the real database."""

from __future__ import annotations

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzyEvent
from app.tests.conftest import TEST_USER
from app.tests.integration._frenzy_draft_seed import seed_event
from app.tests.integration._frenzy_signup_seed import add_member, complete

pytestmark = pytest.mark.integration

_MEMBER = int(TEST_USER["sub"])


async def _late_signup(
    client: AsyncClient, staff: AsyncClient, engine: AsyncEngine, placed: bool
) -> tuple[str, int | None]:
    """A signup made after the draft completes; returns its path and its team."""
    event_id, ids = await seed_event(engine)
    draft = await complete(staff, event_id, ids)
    await add_member(engine, _MEMBER, ["Late Iron"])
    async with AsyncSession(engine) as session:
        event = await session.get(FrenzyEvent, event_id)
        assert event is not None
        event.signups_open = True
        await session.commit()
    path = f"/frenzy/events/{event_id}/signup"
    assert (await client.post(path, json={})).status_code == 201
    if not placed:
        return path, None
    team_id = (await staff.get(draft)).json()["teams"][0]["team_id"]
    sub = {"team_id": team_id, "discord_user_id": str(_MEMBER)}
    assert (await staff.post(f"{draft}/subs", json=sub)).status_code == 200
    return path, team_id


@pytest.mark.parametrize(("placed", "code"), [(False, 204), (True, 409)])
async def test_late_entrant_withdraws_until_placed(
    client: AsyncClient,
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    placed: bool,
    code: int,
) -> None:
    path, _ = await _late_signup(client, staff_client, seed_engine, placed)

    assert (await client.delete(path)).status_code == code


@pytest.mark.parametrize("placed", [False, True])
async def test_my_signup_names_its_team(
    client: AsyncClient,
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    placed: bool,
) -> None:
    _, team_id = await _late_signup(client, staff_client, seed_engine, placed)

    mine = (await client.get("/frenzy/active")).json()["my_signup"]

    assert mine["team_id"] == team_id

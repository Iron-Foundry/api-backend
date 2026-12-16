"""A WOM rename onto an RSN another account row holds, against the real database."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.db.models import Event, User, UserAccount
from app.services.http import WiseOldManHandler
from app.services.name_change import WomNameChangeService
from app.services.rsn_cascade import RsnTakenError, cascade_rsn_change

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("_truncate")]

OWNER = 701_159_674_829_078_559
OTHER = 701_159_674_829_000_001


async def _seed(engine: AsyncEngine, new_owner: int) -> int:
    """Rows as prod held them: the old RSN, and the new RSN already linked."""
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session:
        session.add_all(
            User(
                discord_user_id=user_id,
                discord_username=f"user-{user_id}",
                guild_id=555_000,
                created_at=now,
                updated_at=now,
            )
            for user_id in {OWNER, new_owner}
        )
        await session.flush()
        old = UserAccount(
            discord_user_id=OWNER,
            rsn="Jaakeee",
            rsn_history=["Iron Jaakeee"],
            created_at=now,
        )
        new = UserAccount(
            discord_user_id=new_owner,
            rsn="J5B",
            rsn_history=["Jaakeee"],
            created_at=now,
        )
        session.add_all([old, new])
        await session.flush()
        old_id = old.id
        session.add(
            Event(
                type="loot",
                timestamp=now,
                player_name="Jaakeee",
                user_account_id=old_id,
                data={},
            )
        )
        await session.commit()
    return old_id


async def _accounts(engine: AsyncEngine) -> list[tuple[str, list[str]]]:
    async with AsyncSession(engine) as session:
        rows = await session.execute(
            select(UserAccount.rsn, UserAccount.rsn_history).order_by(UserAccount.id)
        )
        return [(rsn, list(history or [])) for rsn, history in rows]


async def test_same_user_clash_merges_rows(seed_engine: AsyncEngine) -> None:
    await _seed(seed_engine, OWNER)

    async with AsyncSession(seed_engine) as session:
        await cascade_rsn_change(session, "Jaakeee", "J5B")

    async with AsyncSession(seed_engine) as session:
        event = await session.scalar(select(Event))
        kept_id = await session.scalar(
            select(UserAccount.id).where(UserAccount.rsn == "J5B")
        )
    assert await _accounts(seed_engine) == [("J5B", ["Jaakeee", "Iron Jaakeee"])]
    assert event is not None
    assert event.user_account_id == kept_id


async def test_other_user_clash_changes_nothing(seed_engine: AsyncEngine) -> None:
    await _seed(seed_engine, OTHER)

    async with AsyncSession(seed_engine) as session:
        with pytest.raises(RsnTakenError):
            await cascade_rsn_change(session, "Jaakeee", "J5B")

    assert await _accounts(seed_engine) == [
        ("Jaakeee", ["Iron Jaakeee"]),
        ("J5B", ["Jaakeee"]),
    ]


async def test_refused_change_lets_next_change_run(
    seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _seed(seed_engine, OTHER)
    async with AsyncSession(seed_engine) as session:
        session.add(
            UserAccount(
                discord_user_id=OWNER, rsn="Iron Ada", created_at=datetime.now(UTC)
            )
        )
        await session.commit()
    changes = [
        {"id": 1, "status": "approved", "oldName": "Jaakeee", "newName": "J5B"},
        {"id": 2, "status": "approved", "oldName": "Iron Ada", "newName": "Ada"},
    ]
    monkeypatch.setattr(
        WiseOldManHandler, "get_group_name_changes", AsyncMock(return_value=changes)
    )
    monkeypatch.setattr(
        WiseOldManHandler, "get_player_name_changes", AsyncMock(return_value=[])
    )
    service = WomNameChangeService(
        async_sessionmaker(seed_engine), 1, None, "Iron Foundry"
    )

    await service._process()

    assert [rsn for rsn, _ in await _accounts(seed_engine)] == ["Jaakeee", "J5B", "Ada"]

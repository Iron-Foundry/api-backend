"""Rename a linked account to its new RSN, when another account row may already hold it.

A member can link the new RSN before Wise Old Man reports the change. The old row
then merges into the new one. A new RSN that another Discord user holds refuses.
"""

from __future__ import annotations

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    CofferEvent,
    Event,
    FrenzySignup,
    MembershipEvent,
    TileRaceSignup,
    UserAccount,
)

_ACCOUNT_REFERENCES = (
    (Event, Event.user_account_id),
    (CofferEvent, CofferEvent.user_account_id),
    (MembershipEvent, MembershipEvent.user_account_id),
    (FrenzySignup, FrenzySignup.account_id),
    (TileRaceSignup, TileRaceSignup.account_id),
)


class RsnTakenError(Exception):
    """The new RSN is linked to another Discord user, so the rename cannot merge."""

    def __init__(self, old_rsn: str, new_rsn: str) -> None:
        super().__init__(f"{new_rsn} is linked to another user, {old_rsn} kept")
        self.old_rsn = old_rsn
        self.new_rsn = new_rsn


def merged_history(kept: list[str], dropped: list[str], dropped_rsn: str) -> list[str]:
    """The kept row's history, then each older name of the dropped row it lacks."""
    names = list(kept)
    seen = {name.casefold() for name in names}
    for name in [*dropped, dropped_rsn]:
        if name.casefold() not in seen:
            names.append(name)
            seen.add(name.casefold())
    return names


async def _account(session: AsyncSession, rsn: str) -> UserAccount | None:
    return await session.scalar(
        select(UserAccount).where(func.lower(UserAccount.rsn) == rsn.lower())
    )


async def _merge(session: AsyncSession, old: UserAccount, new: UserAccount) -> None:
    for table, column in _ACCOUNT_REFERENCES:
        await session.execute(
            update(table).where(column == old.id).values({column.key: new.id})
        )
    new.rsn_history = merged_history(
        list(new.rsn_history or []), list(old.rsn_history or []), old.rsn
    )
    await session.execute(delete(UserAccount).where(UserAccount.id == old.id))


async def rename_account(session: AsyncSession, old_rsn: str, new_rsn: str) -> None:
    """Move the old RSN's account row to the new RSN. Does not commit.

    Raises `RsnTakenError` when another Discord user holds the new RSN.
    """
    old = await _account(session, old_rsn)
    if old is None:
        return
    new = await _account(session, new_rsn)
    if new is None or new.id == old.id:
        old.rsn_history = [*(old.rsn_history or []), old.rsn]
        old.rsn = new_rsn
        return
    if new.discord_user_id != old.discord_user_id:
        raise RsnTakenError(old_rsn, new_rsn)
    await _merge(session, old, new)

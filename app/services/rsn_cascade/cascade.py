from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    FrenzySubmission,
    PartyChatMessageDB,
    PartyDB,
    PartyMemberDB,
    User,
    UserAccount,
)
from app.routers.frenzy._signup_renames import rename_signups

from .account_rename import rename_account
from .unique_rows import move_unique_rows


async def _cascade_rsn_single(
    session: AsyncSession, old_rsn: str, new_rsn: str, now: datetime
) -> None:
    """Update all data tables for one old_rsn -> new_rsn substitution. Does not commit."""
    await session.execute(
        update(User)
        .where(func.lower(User.rsn) == old_rsn.lower())
        .values(rsn=new_rsn, updated_at=now)
    )
    await move_unique_rows(session, old_rsn, new_rsn)
    await session.execute(
        update(FrenzySubmission)
        .where(func.lower(FrenzySubmission.player_rsn) == old_rsn.lower())
        .values(player_rsn=new_rsn)
    )
    await session.execute(
        update(PartyDB)
        .where(func.lower(PartyDB.leader_rsn) == old_rsn.lower())
        .values(leader_rsn=new_rsn)
    )
    await session.execute(
        update(PartyMemberDB)
        .where(func.lower(PartyMemberDB.rsn) == old_rsn.lower())
        .values(rsn=new_rsn)
    )
    await session.execute(
        update(PartyChatMessageDB)
        .where(func.lower(PartyChatMessageDB.rsn) == old_rsn.lower())
        .values(rsn=new_rsn)
    )


def names_to_cascade(
    old_rsn: str, history: list[str], new_rsn: str, held: set[str]
) -> list[str]:
    """The old RSN and the account's earlier names, without the new RSN or any held name.

    `held` is the lower-case RSNs other account rows hold now, such as the
    member's alts. Their rows keep their names.
    """
    names: list[str] = []
    skip = {new_rsn.lower(), *held}
    for name in [old_rsn, *history]:
        if name.lower() not in skip:
            names.append(name)
            skip.add(name.lower())
    return names


async def _account_history(session: AsyncSession, old_rsn: str) -> list[str]:
    history = await session.scalar(
        select(UserAccount.rsn_history).where(
            func.lower(UserAccount.rsn) == old_rsn.lower()
        )
    )
    return list(history or [])


async def _held_names(session: AsyncSession, old_rsn: str) -> set[str]:
    rows = await session.scalars(
        select(func.lower(UserAccount.rsn)).where(
            func.lower(UserAccount.rsn) != old_rsn.lower()
        )
    )
    return set(rows.all())


async def cascade_rsn_change(session: AsyncSession, old_rsn: str, new_rsn: str) -> None:
    """Rename player_name across all tables when an account changes its RSN.

    Cascades the old RSN and the account's earlier names, so previously-missed
    renames are caught. The member's other accounts keep their names. Commits the
    transaction internally. Raises `RsnTakenError`, with nothing changed, when
    another Discord user holds the new RSN.
    """
    now = datetime.now(UTC)
    historical_rsns = names_to_cascade(
        old_rsn,
        await _account_history(session, old_rsn),
        new_rsn,
        await _held_names(session, old_rsn),
    )

    await rename_account(session, old_rsn, new_rsn)
    for rsn in historical_rsns:
        await _cascade_rsn_single(session, rsn, new_rsn, now)
    await rename_signups(session, {old_rsn: new_rsn})

    await session.commit()

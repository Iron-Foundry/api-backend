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


async def cascade_rsn_change(session: AsyncSession, old_rsn: str, new_rsn: str) -> None:
    """Rename player_name across all tables when a user changes their RSN.

    Cascades all historical RSNs linked to the same user to ensure previously-missed
    renames are caught. Commits the transaction internally.
    """
    now = datetime.now(UTC)

    user_result = await session.execute(
        select(UserAccount.discord_user_id).where(
            func.lower(UserAccount.rsn) == old_rsn.lower()
        )
    )
    discord_user_id = user_result.scalar_one_or_none()

    if discord_user_id:
        all_rsns_result = await session.execute(
            select(UserAccount.rsn).where(
                UserAccount.discord_user_id == discord_user_id,
                func.lower(UserAccount.rsn) != new_rsn.lower(),
            )
        )
        historical_rsns = [row[0] for row in all_rsns_result]
    else:
        historical_rsns = [old_rsn]

    for rsn in historical_rsns:
        await _cascade_rsn_single(session, rsn, new_rsn, now)

    await session.execute(
        update(UserAccount)
        .where(func.lower(UserAccount.rsn) == old_rsn.lower())
        .values(
            rsn=new_rsn, rsn_history=func.array_append(UserAccount.rsn_history, old_rsn)
        )
    )
    await rename_signups(session, {old_rsn: new_rsn})

    await session.commit()

from __future__ import annotations

from collections.abc import Mapping

from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzySignup

from ._draft_roster import sync_participants


async def rename_signups(session: AsyncSession, renames: Mapping[str, str]) -> None:
    """Move the frenzy signups of each old RSN to its new RSN, team rosters too.

    `renames` maps an old RSN to a new one, in any case. Does not commit.
    """
    by_old = {old.lower(): new for old, new in renames.items()}
    if not by_old:
        return
    signups = (
        await session.execute(
            select(FrenzySignup).where(func.lower(FrenzySignup.rsn).in_(by_old))
        )
    ).scalars()
    renamed = list(signups)
    for signup in renamed:
        new_rsn = by_old[signup.rsn.lower()]
        logger.info("Frenzy signup {} renamed to {}", signup.rsn, new_rsn)
        signup.rsn = new_rsn
    await session.flush()
    for event_id in {s.event_id for s in renamed if s.team_id is not None}:
        await sync_participants(session, event_id)

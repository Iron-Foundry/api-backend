from __future__ import annotations

from collections.abc import Mapping

from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzySignup

from ._draft_roster import sync_participants


async def _active_signups(session: AsyncSession, names: set[str]) -> list[FrenzySignup]:
    rows = await session.execute(
        select(FrenzySignup)
        .join(FrenzyEvent, FrenzyEvent.id == FrenzySignup.event_id)
        .where(
            FrenzyEvent.is_active.is_(True),
            func.lower(FrenzySignup.rsn).in_(names),
        )
        .order_by(FrenzySignup.id)
    )
    return list(rows.scalars())


def _free_renames(
    signups: list[FrenzySignup], by_old: Mapping[str, str]
) -> list[tuple[FrenzySignup, str]]:
    holder = {(s.event_id, s.rsn.lower()): s.id for s in signups}
    planned: list[tuple[FrenzySignup, str]] = []
    for signup in signups:
        new_rsn = by_old.get(signup.rsn.lower())
        if new_rsn is None:
            continue
        if holder.get((signup.event_id, new_rsn.lower()), signup.id) != signup.id:
            # Two signups under one name in an event both score each drop of it.
            logger.warning(
                "Frenzy signup {} keeps its name: {} is taken in event {}",
                signup.rsn,
                new_rsn,
                signup.event_id,
            )
            continue
        holder[(signup.event_id, new_rsn.lower())] = signup.id
        planned.append((signup, new_rsn))
    return planned


async def rename_signups(session: AsyncSession, renames: Mapping[str, str]) -> None:
    """Move the signups of each old RSN in active frenzy events to its new RSN.

    `renames` maps an old RSN to a new one, in any case. A signup keeps its RSN
    when another signup of its event holds the new one. Team rosters follow.
    Does not commit.
    """
    by_old = {old.lower(): new for old, new in renames.items()}
    if not by_old:
        return
    names = set(by_old) | {new.lower() for new in by_old.values()}
    planned = _free_renames(await _active_signups(session, names), by_old)
    for signup, new_rsn in planned:
        logger.info("Frenzy signup {} renamed to {}", signup.rsn, new_rsn)
        signup.rsn = new_rsn
    await session.flush()
    for event_id in {s.event_id for s, _ in planned if s.team_id is not None}:
        await sync_participants(session, event_id)

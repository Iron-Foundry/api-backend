"""Each signup's ranking points and in-game clan rank, for the draft and its pool order."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzySignup, PlayerRanking, WomClanRank


@dataclass(frozen=True)
class Standing:
    """Ranking points and in-game clan rank, each keyed by the lowercased RSN."""

    points: dict[str, int]
    clan_ranks: dict[str, str]


async def ranking_points(session: AsyncSession, rsns: list[str]) -> dict[str, int]:
    """The highest ranking points of each RSN, keyed by the lowercased RSN."""
    lowered = {rsn.lower() for rsn in rsns}
    if not lowered:
        return {}
    key = func.lower(PlayerRanking.rsn)
    rows = await session.execute(
        select(key, func.max(PlayerRanking.points))
        .where(key.in_(lowered))
        .group_by(key)
    )
    return dict(rows.tuples().all())


async def clan_ranks(session: AsyncSession, rsns: list[str]) -> dict[str, str]:
    """The in-game clan rank of each RSN from the WOM sync, such as "sapphire"."""
    lowered = {rsn.lower() for rsn in rsns}
    if not lowered:
        return {}
    rows = await session.execute(
        select(WomClanRank.rsn, WomClanRank.clan_rank).where(
            WomClanRank.rsn.in_(lowered)
        )
    )
    return dict(rows.tuples().all())


async def standings(session: AsyncSession, rsns: list[str]) -> Standing:
    """The ranking points and in-game clan rank of each RSN, in two queries."""
    return Standing(
        await ranking_points(session, rsns), await clan_ranks(session, rsns)
    )


def strongest_first(
    signups: list[FrenzySignup], points: dict[str, int]
) -> list[FrenzySignup]:
    """Highest ranking points first; ties go to the earlier signup."""
    return sorted(
        signups, key=lambda s: (-points.get(s.rsn.lower(), 0), s.signed_up_at, s.id)
    )

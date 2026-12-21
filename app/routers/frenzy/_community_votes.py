"""The rules and queries of the frenzy Community Votes, per the operator's rules.

Only a signup of the event votes, one vote a category, which they can move or withdraw. A vote
names another signup of the event, never the voter. Voting never closes.
"""

from __future__ import annotations

from typing import Any, cast

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzySignup, FrenzyVote
from app.db.models.frenzy_votes import VoteCategory


async def active_event(session: AsyncSession) -> FrenzyEvent:
    event = (
        await session.execute(
            select(FrenzyEvent).where(FrenzyEvent.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "No active frenzy event.")
    return event


async def signup_of(
    session: AsyncSession, event_id: int, user: dict[str, Any] | None
) -> FrenzySignup | None:
    """The caller's signup for the event, None when not logged in or not signed up."""
    if user is None:
        return None
    return (
        await session.execute(
            select(FrenzySignup).where(
                FrenzySignup.event_id == event_id,
                FrenzySignup.discord_user_id == int(user["sub"]),
            )
        )
    ).scalar_one_or_none()


async def nominee_rsn(
    session: AsyncSession, event_id: int, voter: FrenzySignup, rsn: str
) -> str:
    """The event signup's own spelling of `rsn`; refuses a voter's own name."""
    found = (
        await session.execute(
            select(FrenzySignup.rsn).where(
                FrenzySignup.event_id == event_id,
                func.lower(FrenzySignup.rsn) == rsn.strip().lower(),
            )
        )
    ).scalar_one_or_none()
    if found is None:
        raise HTTPException(422, "That player is not in the event.")
    if found.lower() == voter.rsn.lower():
        raise HTTPException(422, "You cannot vote for yourself.")
    return found


async def cast_vote(
    session: AsyncSession, event_id: int, category: str, voter: FrenzySignup, rsn: str
) -> None:
    """Give the voter's vote in `category` to `rsn`, moving any vote they held there."""
    row = insert(FrenzyVote).values(
        event_id=event_id,
        category=category,
        voter_discord_id=voter.discord_user_id,
        nominee_rsn=rsn,
    )
    await session.execute(
        row.on_conflict_do_update(
            constraint="uq_frenzy_vote",
            set_={"nominee_rsn": row.excluded.nominee_rsn, "voted_at": func.now()},
        )
    )


async def withdraw_vote(
    session: AsyncSession, event_id: int, category: str, voter: FrenzySignup
) -> bool:
    """Remove the voter's vote in `category`; False when they held none."""
    gone = await session.execute(
        delete(FrenzyVote)
        .where(
            FrenzyVote.event_id == event_id,
            FrenzyVote.category == category,
            FrenzyVote.voter_discord_id == voter.discord_user_id,
        )
        .returning(FrenzyVote.id)
    )
    return gone.first() is not None


async def vote_counts(
    session: AsyncSession, event_id: int
) -> list[tuple[str, str, int]]:
    """Each category's votes by player, the most votes first, then by name."""
    votes = func.count(FrenzyVote.id)
    rows = await session.execute(
        select(FrenzyVote.category, FrenzyVote.nominee_rsn, votes)
        .where(FrenzyVote.event_id == event_id)
        .group_by(FrenzyVote.category, FrenzyVote.nominee_rsn)
        .order_by(FrenzyVote.category, votes.desc(), FrenzyVote.nominee_rsn)
    )
    return [(c, r, n) for c, r, n in rows.all()]


async def votes_of(
    session: AsyncSession, event_id: int, voter: FrenzySignup
) -> dict[VoteCategory, str]:
    """The voter's own vote in each category they voted in."""
    rows = await session.execute(
        select(FrenzyVote.category, FrenzyVote.nominee_rsn).where(
            FrenzyVote.event_id == event_id,
            FrenzyVote.voter_discord_id == voter.discord_user_id,
        )
    )
    # The table's check constraint holds every stored category to VoteCategory.
    return {cast(VoteCategory, c): r for c, r in rows.tuples().all()}

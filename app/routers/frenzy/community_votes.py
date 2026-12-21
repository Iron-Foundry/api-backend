"""The frenzy Community Votes of the running event: read the live counts, cast, move, withdraw."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.frenzy_votes import VOTE_CATEGORIES
from app.dependencies import get_current_user, get_optional_user, get_session

from ._community_votes import (
    active_event,
    cast_vote,
    nominee_rsn,
    signup_of,
    vote_counts,
    votes_of,
    withdraw_vote,
)
from .community_vote_schemas import (
    CategoryVotesOut,
    CommunityVotesOut,
    VoteBody,
    VoteCategory,
    VoteCountOut,
)

router = APIRouter()
NOT_A_PLAYER = "Only the event's players can vote."


@router.get("/active/votes", response_model=CommunityVotesOut)
async def get_community_votes(
    session: AsyncSession = Depends(get_session),
    user: dict[str, Any] | None = Depends(get_optional_user),
) -> CommunityVotesOut:
    """The live counts of each category, and the caller's own votes when they may vote."""
    event = await active_event(session)
    counts = await vote_counts(session, event.id)
    voter = await signup_of(session, event.id, user)
    return CommunityVotesOut(
        categories=[
            CategoryVotesOut(
                category=category,
                counts=[
                    VoteCountOut(rsn=rsn, votes=n)
                    for c, rsn, n in counts
                    if c == category
                ],
            )
            for category in VOTE_CATEGORIES
        ],
        voter_rsn=voter.rsn if voter else None,
        mine=await votes_of(session, event.id, voter) if voter else {},
    )


@router.put("/active/votes/{category}", status_code=204)
async def put_community_vote(
    category: VoteCategory,
    body: VoteBody,
    session: AsyncSession = Depends(get_session),
    user: dict[str, Any] = Depends(get_current_user),
) -> Response:
    """Give the caller's vote in `category` to another player of the event.

    403 for a caller who is not signed up; 422 for a name outside the event or the
    caller's own name. A second vote in the category moves the first.
    """
    event = await active_event(session)
    voter = await signup_of(session, event.id, user)
    if voter is None:
        raise HTTPException(403, NOT_A_PLAYER)
    rsn = await nominee_rsn(session, event.id, voter, body.rsn)
    await cast_vote(session, event.id, category, voter, rsn)
    await session.commit()
    return Response(status_code=204)


@router.delete("/active/votes/{category}", status_code=204)
async def delete_community_vote(
    category: VoteCategory,
    session: AsyncSession = Depends(get_session),
    user: dict[str, Any] = Depends(get_current_user),
) -> Response:
    """Withdraw the caller's vote in `category`; 404 when they hold none there."""
    event = await active_event(session)
    voter = await signup_of(session, event.id, user)
    if voter is None:
        raise HTTPException(403, NOT_A_PLAYER)
    if not await withdraw_vote(session, event.id, category, voter):
        raise HTTPException(404, "You have no vote in that category.")
    await session.commit()
    return Response(status_code=204)

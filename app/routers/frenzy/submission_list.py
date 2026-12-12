"""The staff list of a frenzy event's submissions, filtered and paged."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzySubmission, User
from app.dependencies import get_session
from app.services.page_permissions import require_page_permission

from ._constants import _VALID_SOURCES, _VALID_STATUSES, _VALID_SUBMISSION_TYPES
from ._likely_duplicates import is_likely_duplicate
from ._submission_shape import status_counts, submission_to_dict

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


@router.get("/events/{event_id}/submissions")
async def list_submissions(
    event_id: int,
    team_id: int | None = Query(None),
    status: str | None = Query(None),
    submission_type: str | None = Query(None),
    source: str | None = Query(None),
    player_rsn: str | None = Query(None),
    auto_approved: bool | None = Query(None),
    submitted_after: datetime | None = Query(None),
    submitted_before: datetime | None = Query(None),
    likely_duplicate: bool = Query(False),
    q: str | None = Query(None, min_length=1),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
    _perm: None = _PERM,
) -> dict[str, Any]:
    """List an event's task submissions, filtered by team or review status.

    `status_counts` counts the whole event by status, whatever the filters.
    `likely_duplicate` keeps the manual item submissions sent while ClanSocket
    held the same drop for more than ten minutes.
    """
    event = (
        await session.execute(select(FrenzyEvent).where(FrenzyEvent.id == event_id))
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "Event not found.")

    stmt = select(FrenzySubmission).where(FrenzySubmission.event_id == event_id)
    if team_id is not None:
        stmt = stmt.where(FrenzySubmission.team_id == team_id)
    if status is not None:
        if status not in _VALID_STATUSES:
            raise HTTPException(
                400, f"Invalid status. Must be one of: {_VALID_STATUSES}"
            )
        stmt = stmt.where(FrenzySubmission.status == status)
    if submission_type is not None:
        if submission_type not in _VALID_SUBMISSION_TYPES:
            raise HTTPException(400, "Invalid submission_type.")
        stmt = stmt.where(FrenzySubmission.submission_type == submission_type)
    if source is not None:
        if source not in _VALID_SOURCES:
            raise HTTPException(
                400, f"Invalid source. Must be one of: {_VALID_SOURCES}"
            )
        stmt = stmt.where(FrenzySubmission.source == source)
    if player_rsn is not None:
        stmt = stmt.where(FrenzySubmission.player_rsn.ilike(f"%{player_rsn}%"))
    if auto_approved is not None:
        stmt = stmt.where(FrenzySubmission.auto_approved == auto_approved)
    if submitted_after is not None:
        stmt = stmt.where(FrenzySubmission.submitted_at >= submitted_after)
    if submitted_before is not None:
        stmt = stmt.where(FrenzySubmission.submitted_at <= submitted_before)
    if likely_duplicate:
        stmt = stmt.where(is_likely_duplicate())
    if q is not None:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(
                FrenzySubmission.player_rsn.ilike(like),
                FrenzySubmission.payload["item_name"].astext.ilike(like),
                FrenzySubmission.payload["source_name"].astext.ilike(like),
                FrenzySubmission.payload["name"].astext.ilike(like),
            )
        )

    total = (
        await session.execute(select(func.count()).select_from(stmt.subquery()))
    ).scalar_one()
    rows = (
        (
            await session.execute(
                stmt.order_by(FrenzySubmission.submitted_at.desc())
                .limit(limit)
                .offset(offset)
            )
        )
        .scalars()
        .all()
    )

    reviewer_ids = {s.reviewed_by for s in rows if s.reviewed_by}
    reviewers: dict[int, User] = {}
    if reviewer_ids:
        reviewer_rows = (
            (
                await session.execute(
                    select(User).where(User.discord_user_id.in_(reviewer_ids))
                )
            )
            .scalars()
            .all()
        )
        reviewers = {u.discord_user_id: u for u in reviewer_rows}

    return {
        "total": total,
        "status_counts": await status_counts(session, event_id),
        "limit": limit,
        "offset": offset,
        "submissions": [
            submission_to_dict(
                s, reviewers.get(s.reviewed_by) if s.reviewed_by is not None else None
            )
            for s in rows
        ],
    }

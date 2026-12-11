"""The staff shape of one frenzy submission, with its reviewer's names."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzySubmission, User


async def status_counts(session: AsyncSession, event_id: int) -> dict[str, int]:
    """How many of the event's submissions hold each status, 0 for none."""
    rows = await session.execute(
        select(FrenzySubmission.status, func.count())
        .where(FrenzySubmission.event_id == event_id)
        .group_by(FrenzySubmission.status)
    )
    counts = {"pending": 0, "approved": 0, "rejected": 0}
    counts.update(dict(rows.tuples().all()))
    return counts


def submission_to_dict(
    sub: FrenzySubmission, reviewer: User | None = None
) -> dict[str, Any]:
    return {
        "id": sub.id,
        "event_id": sub.event_id,
        "team_id": sub.team_id,
        "discord_user_id": sub.discord_user_id,
        "player_rsn": sub.player_rsn,
        "source": sub.source,
        "submission_type": sub.submission_type,
        "payload": sub.payload,
        "proof_urls": list(sub.proof_urls or []),
        "status": sub.status,
        "auto_approved": sub.auto_approved,
        "reviewed_by": {
            "discord_user_id": reviewer.discord_user_id,
            "discord_username": reviewer.discord_username,
            "rsn": reviewer.rsn,
        }
        if reviewer
        else None,
        "reviewed_at": sub.reviewed_at.isoformat() if sub.reviewed_at else None,
        "review_notes": sub.review_notes,
        "submitted_at": sub.submitted_at.isoformat(),
        "created_at": sub.created_at.isoformat(),
    }

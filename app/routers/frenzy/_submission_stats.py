"""The submission counts of a frenzy event, shown on the public standings."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzySubmission


def submission_stats(rows: list[tuple[str, bool, int]]) -> dict[str, int]:
    """The four counts from (status, auto_approved, count) rows.

    `total` counts every submission, pending ones included. `manual_accepted` is
    an approved submission without the auto-approval flag.
    """
    counts = {"total": 0, "rejected": 0, "auto_accepted": 0, "manual_accepted": 0}
    for status, auto, count in rows:
        counts["total"] += count
        if status == "rejected":
            counts["rejected"] += count
        elif status == "approved":
            counts["auto_accepted" if auto else "manual_accepted"] += count
    return counts


async def load_submission_stats(session: AsyncSession, event_id: int) -> dict[str, int]:
    """The event's four submission counts, from one grouped query."""
    rows = await session.execute(
        select(
            FrenzySubmission.status,
            FrenzySubmission.auto_approved,
            func.count(),
        )
        .where(FrenzySubmission.event_id == event_id)
        .group_by(FrenzySubmission.status, FrenzySubmission.auto_approved)
    )
    return submission_stats([(s, bool(a), int(c)) for s, a, c in rows.all()])

"""Likely duplicates: manual item submissions sent while ClanSocket held the same drop."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import ColumnElement, and_, exists, func
from sqlalchemy.orm import aliased

from app.db.models import FrenzySubmission

from ._clansocket_submissions import CLANSOCKET_SOURCE

# A ClanSocket submission stored this long after its drop counts as held.
LATE_AFTER = timedelta(minutes=10)
# A manual submission this close outside the hold still counts.
SLACK = timedelta(minutes=10)


def is_likely_duplicate() -> ColumnElement[bool]:
    """True for a manual item submission whose drop ClanSocket stored late.

    The ClanSocket submission has the same event, team, player and item. It was
    stored more than `LATE_AFTER` after its drop, and the manual one was sent
    between the drop and that store, `SLACK` allowed on each side.
    """
    manual = FrenzySubmission
    clansocket = aliased(FrenzySubmission)
    return and_(
        manual.source != CLANSOCKET_SOURCE,
        manual.submission_type == "item",
        exists().where(
            clansocket.event_id == manual.event_id,
            clansocket.team_id == manual.team_id,
            clansocket.source == CLANSOCKET_SOURCE,
            func.lower(clansocket.player_rsn) == func.lower(manual.player_rsn),
            func.lower(clansocket.payload["item_name"].astext)
            == func.lower(manual.payload["item_name"].astext),
            clansocket.created_at - clansocket.submitted_at > LATE_AFTER,
            manual.created_at.between(
                clansocket.submitted_at - SLACK, clansocket.created_at + SLACK
            ),
        ),
    )

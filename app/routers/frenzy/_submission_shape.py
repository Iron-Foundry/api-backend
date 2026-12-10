"""The staff shape of one frenzy submission, with its reviewer's names."""

from __future__ import annotations

from typing import Any

from app.db.models import FrenzySubmission, User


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

"""Public route: one team's points history in the active frenzy event."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam, FrenzyTemplate
from app.dependencies import get_session

from ._player_fold import PlayerFold
from ._player_points import gains, obtained_order, with_wom_shares
from ._scoring import _compute_scores_from_progress
from ._wom_shares import tracked_names

router = APIRouter()


@router.get("/active/teams/{team_slug}/history")
async def get_team_history(
    team_slug: str,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """The team's points after each approved submission, and each player's share."""
    event = (
        await session.execute(
            select(FrenzyEvent).where(FrenzyEvent.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "No active frenzy event.")

    team = (
        await session.execute(
            select(FrenzyTeam).where(
                FrenzyTeam.event_id == event.id, FrenzyTeam.slug == team_slug
            )
        )
    ).scalar_one_or_none()
    if team is None:
        raise HTTPException(404, "Team not found.")

    template = (
        await session.execute(
            select(FrenzyTemplate).where(FrenzyTemplate.id == event.template_id)
        )
    ).scalar_one()

    approved_subs = (
        (
            await session.execute(
                select(FrenzySubmission)
                .where(
                    FrenzySubmission.team_id == team.id,
                    FrenzySubmission.status == "approved",
                )
                .order_by(FrenzySubmission.submitted_at)
            )
        )
        .scalars()
        .all()
    )

    wom = team.wom_progress or {}
    skip = tracked_names(wom)
    fold = PlayerFold()
    before: dict[str, float] = {}
    points_series: list[dict[str, Any]] = []
    for sub in obtained_order(approved_subs):
        fold.add(template, sub)
        scores = _compute_scores_from_progress(
            template,
            fold.item_progress,
            fold.progress(fold.activity_values),
            fold.progress(fold.milestone_values),
        )
        after = fold.player_totals(template, skip)
        points_series.append(
            {
                "timestamp": sub.submitted_at.isoformat(),
                "total_points": scores["total"],
                "player_rsn": sub.player_rsn,
                "player_gains": gains(before, after),
                "submission_type": sub.submission_type,
                "payload": sub.payload,
            }
        )
        before = after

    return {
        "team_slug": team_slug,
        "series": points_series,
        "player_contribution": with_wom_shares(template, before, wom),
    }

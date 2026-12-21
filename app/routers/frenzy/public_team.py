"""The public detail of one team in the running frenzy event."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam, FrenzyTemplate
from app.dependencies import get_session

from ._player_points import player_points
from ._progress import _apply_pending_submissions
from ._scoring import _compute_scores_from_progress, _compute_team_scores

router = APIRouter()


@router.get("/active/teams/{team_slug}")
async def get_active_team_detail(
    team_slug: str,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Full team detail: template merged with team progress and computed scores."""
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
    scores = _compute_team_scores(template, team)

    pending_subs = (
        (
            await session.execute(
                select(FrenzySubmission).where(
                    FrenzySubmission.team_id == team.id,
                    FrenzySubmission.status == "pending",
                )
            )
        )
        .scalars()
        .all()
    )

    if pending_subs:
        pi, pa, pm = _apply_pending_submissions(
            team.item_progress or {},
            team.activity_progress or {},
            team.milestone_progress or {},
            pending_subs,
        )
        pending_points = (
            _compute_scores_from_progress(template, pi, pa, pm)["total"]
            - scores["total"]
        )
    else:
        pending_points = 0.0

    approved_subs = (
        (
            await session.execute(
                select(FrenzySubmission).where(
                    FrenzySubmission.team_id == team.id,
                    FrenzySubmission.status == "approved",
                )
            )
        )
        .scalars()
        .all()
    )
    player_contribution = player_points(
        template, approved_subs, team.wom_progress or {}
    )

    return {
        "id": team.id,
        "name": team.name,
        "slug": team.slug,
        "icon_url": team.icon_url,
        "participants": team.participants or [],
        "template": {
            "tiers": template.tiers,
            "activities": template.activities,
            "milestones": template.milestones,
            "multipliers": template.multipliers,
            "section_icons": template.section_icons,
        },
        "progress": {
            "item_progress": team.item_progress,
            "activity_progress": team.activity_progress,
            "milestone_progress": team.milestone_progress,
        },
        "scores": scores,
        "pending_points": pending_points,
        "player_contribution": player_contribution,
    }

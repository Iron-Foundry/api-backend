"""The ranked points of a frenzy event's teams, approved and pending."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam, FrenzyTemplate

from ._progress import _apply_pending_submissions
from ._scoring import _compute_scores_from_progress, _compute_team_scores


async def _pending_by_team(
    session: AsyncSession, event_id: int
) -> dict[int, list[FrenzySubmission]]:
    rows = await session.execute(
        select(FrenzySubmission).where(
            FrenzySubmission.event_id == event_id,
            FrenzySubmission.status == "pending",
        )
    )
    pending: dict[int, list[FrenzySubmission]] = {}
    for sub in rows.scalars():
        pending.setdefault(sub.team_id, []).append(sub)
    return pending


def _pending_points(
    template: FrenzyTemplate, team: FrenzyTeam, pending: list[FrenzySubmission]
) -> float:
    if not pending:
        return 0.0
    items, activities, milestones = _apply_pending_submissions(
        team.item_progress or {},
        team.activity_progress or {},
        team.milestone_progress or {},
        pending,
    )
    with_pending = _compute_scores_from_progress(
        template, items, activities, milestones
    )
    return with_pending["total"] - _compute_team_scores(template, team)["total"]


async def ranked_teams(
    session: AsyncSession, event: FrenzyEvent, template: FrenzyTemplate
) -> list[dict[str, Any]]:
    """Each team's points, most points first. `colour_index` is the board order."""
    teams = await session.execute(
        select(FrenzyTeam)
        .where(FrenzyTeam.event_id == event.id)
        .order_by(FrenzyTeam.sort_order, FrenzyTeam.id)
    )
    pending = await _pending_by_team(session, event.id)
    rows = []
    for index, team in enumerate(teams.scalars()):
        scores = _compute_team_scores(template, team)
        rows.append(
            {
                "id": team.id,
                "name": team.name,
                "slug": team.slug,
                "icon_url": team.icon_url,
                "sort_order": team.sort_order,
                "colour_index": index,
                "total_points": scores["total"],
                "pending_points": _pending_points(
                    template, team, pending.get(team.id, [])
                ),
                "tier_points": scores["tier_points"],
                "activity_points": scores["activity_points"],
                "milestone_points": scores["milestone_points"],
            }
        )
    rows.sort(key=lambda t: t["total_points"], reverse=True)
    return rows

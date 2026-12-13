"""Public route: the points history of all teams of the active frenzy event."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam, FrenzyTemplate
from app.dependencies import get_session

from ._scoring import _compute_scores_from_progress

router = APIRouter()


@router.get("/active/history")
async def get_event_history(
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """All teams' cumulative points over time, each step with the player it came from."""
    event = (
        await session.execute(
            select(FrenzyEvent).where(FrenzyEvent.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "No active frenzy event.")

    teams = (
        (
            await session.execute(
                select(FrenzyTeam).where(FrenzyTeam.event_id == event.id)
            )
        )
        .scalars()
        .all()
    )
    template = (
        await session.execute(
            select(FrenzyTemplate).where(FrenzyTemplate.id == event.template_id)
        )
    ).scalar_one()

    all_subs = (
        (
            await session.execute(
                select(FrenzySubmission)
                .where(
                    FrenzySubmission.event_id == event.id,
                    FrenzySubmission.status == "approved",
                )
                .order_by(FrenzySubmission.submitted_at)
            )
        )
        .scalars()
        .all()
    )

    item_states: dict[int, dict[str, int]] = {t.id: {} for t in teams}
    act_states: dict[int, dict[str, dict[int, int]]] = {t.id: {} for t in teams}
    mil_states: dict[int, dict[str, dict[int, int]]] = {t.id: {} for t in teams}
    team_series: dict[int, list[dict[str, Any]]] = {t.id: [] for t in teams}

    for sub in all_subs:
        tid = sub.team_id
        p = sub.payload or {}
        if sub.submission_type == "item":
            key = f"{p['tier']}.{p['source_name']}.{p['item_name']}"
            item_states[tid][key] = item_states[tid].get(key, 0) + p.get("quantity", 1)
        elif sub.submission_type == "activity":
            name = p["name"]
            uid = sub.discord_user_id
            act_states[tid].setdefault(name, {})
            act_states[tid][name][uid] = max(
                act_states[tid][name].get(uid, 0), p.get("value", 0)
            )
        elif sub.submission_type == "milestone":
            name = p["name"]
            uid = sub.discord_user_id
            mil_states[tid].setdefault(name, {})
            mil_states[tid][name][uid] = max(
                mil_states[tid][name].get(uid, 0), p.get("value", 0)
            )

        act_p = {n: sum(v.values()) for n, v in act_states[tid].items()}
        mil_p = {n: sum(v.values()) for n, v in mil_states[tid].items()}
        scores = _compute_scores_from_progress(template, item_states[tid], act_p, mil_p)
        team_series[tid].append(
            {
                "timestamp": sub.submitted_at.isoformat(),
                "total_points": scores["total"],
                "player_rsn": sub.player_rsn,
            }
        )

    return {
        "teams": [
            {"id": t.id, "name": t.name, "slug": t.slug, "series": team_series[t.id]}
            for t in teams
        ]
    }

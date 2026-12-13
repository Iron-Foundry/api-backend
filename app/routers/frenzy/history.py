"""Public route: one team's points history in the active frenzy event."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam, FrenzyTemplate
from app.dependencies import get_session

from ._scoring import _calc_item_pts, _compute_scores_from_progress

router = APIRouter()


@router.get("/active/teams/{team_slug}/history")
async def get_team_history(
    team_slug: str,
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Time-series of cumulative approved points for a team, plus per-player contribution."""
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

    item_p: dict[str, int] = {}
    act_by_player: dict[str, dict[int, int]] = {}
    mil_by_player: dict[str, dict[int, int]] = {}
    points_series: list[dict[str, Any]] = []
    player_contribution: dict[str, float] = {}

    for sub in approved_subs:
        p = sub.payload or {}
        if sub.submission_type == "item":
            key = f"{p['tier']}.{p['source_name']}.{p['item_name']}"
            item_p[key] = item_p.get(key, 0) + p.get("quantity", 1)
        elif sub.submission_type == "activity":
            name = p["name"]
            uid = sub.discord_user_id
            act_by_player.setdefault(name, {})
            act_by_player[name][uid] = max(
                act_by_player[name].get(uid, 0), p.get("value", 0)
            )
        elif sub.submission_type == "milestone":
            name = p["name"]
            uid = sub.discord_user_id
            mil_by_player.setdefault(name, {})
            mil_by_player[name][uid] = max(
                mil_by_player[name].get(uid, 0), p.get("value", 0)
            )

        act_p = {n: sum(v.values()) for n, v in act_by_player.items()}
        mil_p = {n: sum(v.values()) for n, v in mil_by_player.items()}
        scores = _compute_scores_from_progress(template, item_p, act_p, mil_p)

        if sub.submission_type == "item":
            item_pts = 0.0
            tier_name = p.get("tier", "")
            src_name = p.get("source_name", "")
            item_name = p.get("item_name", "")
            for source in (template.tiers or {}).get(tier_name, {}).get("sources", []):
                if source.get("name") == src_name:
                    for item in source.get("items", []):
                        if item.get("name") == item_name:
                            item_pts = _calc_item_pts(item, p.get("quantity", 1))
                            break
            player_contribution[sub.player_rsn] = (
                player_contribution.get(sub.player_rsn, 0.0) + item_pts
            )

        points_series.append(
            {
                "timestamp": sub.submitted_at.isoformat(),
                "total_points": scores["total"],
                "player_rsn": sub.player_rsn,
                "submission_type": sub.submission_type,
                "payload": sub.payload,
            }
        )

    return {
        "team_slug": team_slug,
        "series": points_series,
        "player_contribution": player_contribution,
    }

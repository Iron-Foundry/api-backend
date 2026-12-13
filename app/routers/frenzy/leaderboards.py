"""Public route: the active frenzy event's WOM leaderboards, served from Valkey."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent
from app.dependencies import get_session, get_valkey

from ._constants import _LB_FRESH_KEY, _LB_STALE_KEY
from ._osrs_cache import _build_lb_cache

router = APIRouter()


@router.get("/leaderboards")
async def get_leaderboards(
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> dict[str, Any]:
    """Leaderboard data with Valkey stale-while-revalidate."""
    event = (
        await session.execute(
            select(FrenzyEvent).where(FrenzyEvent.is_active.is_(True))
        )
    ).scalar_one_or_none()

    metrics: list[str] = []
    wom_comp_id: int | None = None
    if event:
        metrics = event.leaderboard_metrics or []
        wom_comp_id = event.wom_comp_id

    fresh = await valkey.get(_LB_FRESH_KEY)
    if fresh:
        return {"data": json.loads(fresh), "pending_metrics": []}

    stale = await valkey.get(_LB_STALE_KEY)
    if stale:
        background_tasks.add_task(_build_lb_cache, valkey, wom_comp_id, metrics)
        return {"data": json.loads(stale), "pending_metrics": [], "stale": True}

    if metrics:
        background_tasks.add_task(_build_lb_cache, valkey, wom_comp_id, metrics)

    return {"data": [], "pending_metrics": metrics, "stale": False}

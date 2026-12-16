from __future__ import annotations

from fastapi import APIRouter, Depends, Path
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.dependencies import get_session, get_valkey
from app.services.final_stats import FinalStatsOut, final_stats

router = APIRouter()


@router.get(
    "/final-stats/{rsn}",
    summary="Read a member's Final Stats facts",
    response_model=FinalStatsOut,
)
async def read_final_stats(
    rsn: str = Path(min_length=1, max_length=12),
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> FinalStatsOut:
    """The facts of a hardcore death's Final Stats images that Wise Old Man lacks.

    The notable items are the member's 20 most valuable loot drops the clan saw,
    each item once. The collection log and the combat achievements come from the
    member's newest ClanSocket snapshots, and are null when there is none. The
    rarest logged items rank by their best OSRSClans drop chance.
    """
    return await final_stats(session, valkey, rsn)

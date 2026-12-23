from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from valkey.asyncio import Valkey

from app.dependencies import get_valkey
from app.docs import responses
from app.services.leaderboard_models import LeaderboardModels, leaderboard_models
from app.services.osrsclans.client import OsrsClansError

router = APIRouter(prefix="/leaderboard-models", responses=responses.PROXIED)


@router.get("")
async def get_leaderboard_models(
    valkey: Annotated[Valkey, Depends(get_valkey)],
) -> LeaderboardModels:
    """Return the OSRSClans 3D model addresses of the leaderboard stages.

    `gear` holds a player in the gear of each clan rank gem, in the stand stance of
    the weapon. `bosses` holds the bosses that the page finds by name, with null for
    a boss OSRSClans has no model of. A copy lasts a day.
    """
    try:
        return await leaderboard_models(valkey)
    except OsrsClansError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

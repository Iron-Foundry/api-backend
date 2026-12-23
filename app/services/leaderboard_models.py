"""The OSRSClans 3D model addresses of the leaderboard stages.

The gear of each clan rank is the gear of the frenzy player cards. A named boss is one
whose own leaderboard still sleeps or has no model, so its NPC is found by name.
"""

from __future__ import annotations

from pydantic import BaseModel
from valkey.asyncio import Valkey

from app.services.frenzy_player_cards.models_lookup import boss_models, gear_models

NAMED_BOSSES = (
    "Abyssal Sire",
    "Brutus",
    "Chambers of Xeric",
    "Doom of Mokhaiotl",
    "Duke Sucellus",
    "Royal Titans",
    "Sarachnis",
    "Scorpia",
    "The Fractured Archive",
    "The Mad Angel",
    "The Nightmare",
    "Yama",
)
CACHE_KEY = "osrsclans:leaderboard-models"
CACHE_TTL_SECONDS = 24 * 3600


class LeaderboardModels(BaseModel):
    """A model address per clan rank gem and per named boss, null for a boss without one."""

    gear: dict[str, str]
    bosses: dict[str, str | None]


async def leaderboard_models(valkey: Valkey) -> LeaderboardModels:
    """Return the addresses, from the day's copy when one exists.

    Raises `OsrsClansError` when OSRSClans does not answer, and then keeps no copy.
    """
    cached = await valkey.get(CACHE_KEY)
    if cached:
        return LeaderboardModels.model_validate_json(cached)
    models = LeaderboardModels(
        gear=await gear_models(valkey),
        bosses=await boss_models(valkey, NAMED_BOSSES),
    )
    await valkey.set(CACHE_KEY, models.model_dump_json(), ex=CACHE_TTL_SECONDS)
    return models

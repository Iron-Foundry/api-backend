"""The Valkey copies of the player card stats, model addresses and item prices, per event.

The gunicorn workers each run the service, so a build first claims its event for most of
the hour; the other workers skip it.
"""

from __future__ import annotations

import json
from typing import Any

from valkey.asyncio import Valkey

STATS_TTL = 3 * 3600
MODELS_TTL = 24 * 3600
CLAIM_SECONDS = 3300


def stats_key(event_id: int) -> str:
    return f"frenzy:player-cards:stats:{event_id}"


def models_key(event_id: int) -> str:
    return f"frenzy:player-cards:models:{event_id}"


def prices_key(event_id: int) -> str:
    return f"frenzy:player-cards:prices:{event_id}"


def claim_key(event_id: int) -> str:
    return f"frenzy:player-cards:claim:{event_id}"


async def claim_build(valkey: Valkey, event_id: int) -> bool:
    """True when no worker built the event's player cards in the last 55 minutes."""
    return bool(await valkey.set(claim_key(event_id), "1", ex=CLAIM_SECONDS, nx=True))


async def _read(valkey: Valkey, key: str) -> dict[str, Any] | None:
    held = await valkey.get(key)
    return json.loads(held) if held else None


async def read_stats(valkey: Valkey, event_id: int) -> dict[str, Any] | None:
    """The event's stats copy, None before the first build."""
    return await _read(valkey, stats_key(event_id))


async def read_models(valkey: Valkey, event_id: int) -> dict[str, Any] | None:
    """The event's model addresses copy, None before the first build."""
    return await _read(valkey, models_key(event_id))


async def read_prices(
    valkey: Valkey, event_id: int
) -> dict[str, dict[str, int]] | None:
    """The event's item prices by rate source and item name, None before the first build."""
    return await _read(valkey, prices_key(event_id))

"""How rare each collection log item is: 1 in N, the best OSRSClans chance across its sources.

All collection log rates come in a few pages of 500 rows, each cached for an hour,
so a Final Stats image never asks OSRSClans once per item.
"""

from __future__ import annotations

from collections.abc import Iterable

from valkey.asyncio import Valkey

from app.services.osrsclans.loot_rate_models import LootRate
from app.services.osrsclans.loot_rates import LootRateAsk, cached_loot_rates

PAGE_SIZE = 500


def best_chance(rate: LootRate) -> float | None:
    chances = [c for c in (rate.chance, rate.chance_per_raid) if c]
    return max(chances) if chances else None


def one_in(rates: Iterable[LootRate]) -> dict[int, int]:
    """item id -> N of its best 1 in N chance."""
    best: dict[int, float] = {}
    for rate in rates:
        chance = best_chance(rate)
        if rate.item_id is None or chance is None:
            continue
        best[rate.item_id] = max(chance, best.get(rate.item_id, 0.0))
    return {item_id: max(1, round(1 / chance)) for item_id, chance in best.items()}


async def collection_log_rarity(valkey: Valkey) -> dict[int, int]:
    rates: list[LootRate] = []
    offset = 0
    while True:
        ask = LootRateAsk(collection_log=True, limit=PAGE_SIZE, offset=offset)
        page = await cached_loot_rates(valkey, ask)
        rates += page.items
        offset += PAGE_SIZE
        if offset >= page.total or not page.items:
            return one_in(rates)

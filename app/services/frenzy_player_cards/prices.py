"""The Grand Exchange price of each card item, from the OSRSClans loot rates of its source.

A card item keeps the OSRSClans source key of its picked rate row (`rate_source`), so one
cached query a source gives the prices of all its items. The service rebuilds the map with
the model addresses, once a day.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from loguru import logger
from valkey.asyncio import Valkey

from app.services.osrsclans.client import OsrsClansError
from app.services.osrsclans.loot_rate_models import LootRate
from app.services.osrsclans.loot_rates import LootRateAsk, cached_loot_rates

# The loot rates route serves at most 100 rows a page; a boss source has fewer.
ROWS_PER_SOURCE = 100


def rate_sources(tiers: Mapping[str, Any]) -> set[str]:
    """The OSRSClans source keys of all card items that came from a loot rate row."""
    return {
        item["rate_source"]
        for tier in tiers.values()
        for source in tier.get("sources", [])
        for item in source.get("items", [])
        if item.get("rate_source")
    }


def price_map(rows: Iterable[LootRate]) -> dict[str, int]:
    """Each item's price by its name; an item OSRSClans has no price for is left out."""
    return {r.item_name: r.ge_price for r in rows if r.ge_price is not None}


async def item_prices(
    valkey: Valkey, tiers: Mapping[str, Any]
) -> dict[str, dict[str, int]]:
    """Each rate source's item prices. A failed source is logged and left out."""
    out: dict[str, dict[str, int]] = {}
    for source in sorted(rate_sources(tiers)):
        ask = LootRateAsk(source=source, limit=ROWS_PER_SOURCE)
        try:
            page = await cached_loot_rates(valkey, ask)
        except OsrsClansError as exc:
            # One source's prices are independent of the others: its drops show no price.
            logger.warning("frenzy player cards: no prices for {} - {}", source, exc)
            continue
        out[source] = price_map(page.items)
    logger.info("frenzy player cards: prices for {} sources", len(out))
    return out

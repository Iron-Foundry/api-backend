"""The OSRSClans loot rate and drop source queries.

OSRSClans copies the OSRS Wiki drop tables once a day. `client.cached_page`
sends and caches each query.
"""

from __future__ import annotations

from dataclasses import dataclass

from osrsclans import AsyncClient
from osrsclans.models import LootCategory as WireLootCategory
from osrsclans.models import PaginatedLootRateOut, PaginatedLootSourceOut
from valkey.asyncio import Valkey

from app.services.osrsclans.client import cached_page
from app.services.osrsclans.loot_rate_models import (
    LootCategory,
    LootRatePage,
    LootSourcePage,
)


def _wire_category(category: LootCategory | None) -> WireLootCategory | None:
    return WireLootCategory(category) if category else None


@dataclass(frozen=True)
class LootRateAsk:
    """The filters and window of one `/loot-rates` query."""

    item: int | None = None
    source: str | None = None
    page: str | None = None
    category: LootCategory | None = None
    wom_metric: str | None = None
    q: str | None = None
    level: int | None = None
    points: int | None = None
    raid_level: int | None = None
    limit: int = 50
    offset: int = 0
    collection_log: bool | None = None

    async def send(self, api: AsyncClient) -> PaginatedLootRateOut:
        return await api.list_loot_rates(
            item=self.item,
            source=self.source,
            page=self.page,
            category=_wire_category(self.category),
            wom_metric=self.wom_metric,
            q=self.q,
            level=self.level,
            points=self.points,
            raid_level=self.raid_level,
            limit=self.limit,
            offset=self.offset,
            collection_log=self.collection_log,
        )


@dataclass(frozen=True)
class LootSourceAsk:
    """The filters and window of one `/loot-rates/sources` query."""

    page: str | None = None
    category: LootCategory | None = None
    wom_metric: str | None = None
    q: str | None = None
    limit: int = 50
    offset: int = 0
    collection_log: bool | None = None

    async def send(self, api: AsyncClient) -> PaginatedLootSourceOut:
        return await api.list_loot_rate_sources(
            page=self.page,
            category=_wire_category(self.category),
            wom_metric=self.wom_metric,
            q=self.q,
            limit=self.limit,
            offset=self.offset,
            collection_log=self.collection_log,
        )


async def cached_loot_rates(valkey: Valkey, ask: LootRateAsk) -> LootRatePage:
    """Return one window of loot rates, from the cache when a copy is current."""
    return await cached_page(valkey, ask, LootRatePage)


async def cached_loot_sources(valkey: Valkey, ask: LootSourceAsk) -> LootSourcePage:
    """Return one window of drop sources, from the cache when a copy is current."""
    return await cached_page(valkey, ask, LootSourcePage)

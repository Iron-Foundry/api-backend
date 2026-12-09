"""The OSRSClans NPC and sprite queries.

A frenzy card takes its image from one of these results. The image links to
Foundry's image route, which keeps a copy (see `images`).
"""

from __future__ import annotations

from dataclasses import dataclass

from osrsclans import AsyncClient
from osrsclans.models import (
    PaginatedNpcOut,
    PaginatedSpriteOut,
    SpriteGroupOut,
    SpriteOut,
)
from osrsclans.types import UNSET, Unset
from valkey.asyncio import Valkey

from app.services.osrsclans.art_models import (
    OsrsNpcPage,
    OsrsSprite,
    OsrsSpritePage,
    SpriteCategories,
)
from app.services.osrsclans.client import cached_page


def _categories(category: str | None) -> list[str] | Unset:
    return [category] if category else UNSET


@dataclass(frozen=True)
class NpcSearchAsk:
    """One `/osrs/npcs/search` query: NPCs whose name holds `q`."""

    q: str
    limit: int = 20
    offset: int = 0

    async def send(self, api: AsyncClient) -> PaginatedNpcOut:
        return await api.search_npcs(q=self.q, limit=self.limit, offset=self.offset)


@dataclass(frozen=True)
class SpriteSearchAsk:
    """One `/osrs/sprites/search` query: sprites whose name holds `q`."""

    q: str
    limit: int = 20
    offset: int = 0
    category: str | None = None

    async def send(self, api: AsyncClient) -> PaginatedSpriteOut:
        return await api.search_sprites(
            q=self.q,
            limit=self.limit,
            offset=self.offset,
            category=_categories(self.category),
        )


@dataclass(frozen=True)
class SpriteWindowAsk:
    """One `/osrs/sprites` query: a window of sprites in id order."""

    limit: int = 50
    offset: int = 0
    category: str | None = None

    async def send(self, api: AsyncClient) -> PaginatedSpriteOut:
        return await api.list_sprites(
            limit=self.limit, offset=self.offset, category=_categories(self.category)
        )


@dataclass(frozen=True)
class SpriteAsk:
    """One `/osrs/sprites/{sprite_id}` query."""

    sprite_id: int

    async def send(self, api: AsyncClient) -> SpriteOut:
        return await api.get_sprite(self.sprite_id)


@dataclass(frozen=True)
class SpriteCategoriesAsk:
    """The one `/osrs/sprites/categories` query."""

    async def send(self, api: AsyncClient) -> list[SpriteGroupOut]:
        return await api.list_sprite_categories()


async def cached_npcs(valkey: Valkey, ask: NpcSearchAsk) -> OsrsNpcPage:
    """Return one window of NPCs, from the cache when a copy is current."""
    return await cached_page(valkey, ask, OsrsNpcPage)


async def cached_sprites(
    valkey: Valkey, ask: SpriteSearchAsk | SpriteWindowAsk
) -> OsrsSpritePage:
    """Return one window of sprites, from the cache when a copy is current."""
    return await cached_page(valkey, ask, OsrsSpritePage)


async def cached_sprite(valkey: Valkey, sprite_id: int) -> OsrsSprite:
    """Return one sprite. Raises `OsrsClansNotFoundError` for an id the game lacks."""
    return await cached_page(valkey, SpriteAsk(sprite_id), OsrsSprite)


async def cached_sprite_categories(valkey: Valkey) -> SpriteCategories:
    """Return every sprite category, from the cache when a copy is current."""
    return await cached_page(valkey, SpriteCategoriesAsk(), SpriteCategories)

"""Background service: the active frenzy event's player card stats, 3D models and item prices.

Each hour it reads the clan's Wise Old Man group gains into one Valkey copy per event.
The model addresses change only with the OSRSClans game cache, so a copy lasts a day and
rebuilds when a card has no address yet; the item prices rebuild with it. A failed part
never stops the other part.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
from datetime import UTC, datetime

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzyTemplate
from app.routers.frenzy._event_players import EventPlayer, event_players
from app.services.http import WiseOldManHandler, WomPriority

from .build import build_stats
from .models_lookup import boss_models, gear_models
from .prices import item_prices
from .store import (
    MODELS_TTL,
    STATS_TTL,
    claim_build,
    models_key,
    prices_key,
    read_models,
    read_prices,
    stats_key,
)

POLL_SECONDS = 3600


class FrenzyPlayerCardsService:
    """Keeps the stats and the model addresses of the active event's player cards."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None,
        valkey: Valkey,
        group_id: int,
    ) -> None:
        self._session_factory = session_factory
        self._valkey = valkey
        self._group_id = group_id
        self._task: asyncio.Task[None] | None = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        self._task = asyncio.create_task(self._poll_loop(), name="frenzy-player-cards")
        logger.info("FrenzyPlayerCardsService started (poll={}s)", POLL_SECONDS)

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        logger.info("FrenzyPlayerCardsService stopped")

    async def _poll_loop(self) -> None:
        while True:
            try:
                await self.refresh()
            except Exception as exc:
                # The next hour retries; one failed database read must not end the loop.
                logger.warning("FrenzyPlayerCardsService: refresh failed - {}", exc)
            await asyncio.sleep(POLL_SECONDS)

    async def refresh(self) -> None:
        """Rebuild the stats and, where due, the model addresses of the active event."""
        if not self._session_factory:
            return
        async with self._session_factory() as session:
            event = (
                await session.execute(
                    select(FrenzyEvent).where(FrenzyEvent.is_active.is_(True))
                )
            ).scalar_one_or_none()
            if event is None:
                return
            template = await session.get(FrenzyTemplate, event.template_id)
            if template is None:
                return
            players = await event_players(session, event, template)
        if not await claim_build(self._valkey, event.id):
            return
        try:
            await self._models(event.id, template, players)
        except Exception as exc:
            # The stats need no models; a failed OSRSClans read must not skip them.
            logger.warning("FrenzyPlayerCardsService: models failed - {}", exc)
        try:
            await self._stats(event, template, players)
        except Exception as exc:
            # The next hour retries; a failed WOM read must not end the loop.
            logger.warning("FrenzyPlayerCardsService: stats failed - {}", exc)

    async def _models(
        self, event_id: int, template: FrenzyTemplate, players: list[EventPlayer]
    ) -> None:
        cards = sorted({c["name"] for p in players for c in p.cards()})
        held = await read_models(self._valkey, event_id)
        priced = await read_prices(self._valkey, event_id) is not None
        if held is not None and priced and set(cards) <= set(held["bosses"]):
            return
        logger.info("FrenzyPlayerCardsService: models for {} cards", len(cards))
        body = {
            "bosses": await boss_models(self._valkey, cards),
            "gear": await gear_models(self._valkey),
        }
        await self._valkey.set(models_key(event_id), json.dumps(body), ex=MODELS_TTL)
        prices = await item_prices(self._valkey, template.tiers or {})
        await self._valkey.set(prices_key(event_id), json.dumps(prices), ex=MODELS_TTL)

    async def _stats(
        self, event: FrenzyEvent, template: FrenzyTemplate, players: list[EventPlayer]
    ) -> None:
        logger.info("FrenzyPlayerCardsService: stats for event {}", event.id)
        async with WiseOldManHandler(
            api_key=os.getenv("WOM_API_KEY"),
            discord_contact=os.getenv("WOM_DISCORD_CONTACT"),
            priority=WomPriority.LOW,
        ) as wom:
            stats = await build_stats(wom, self._group_id, event, template, players)
        body = {"built_at": datetime.now(UTC).isoformat(), "players": stats}
        await self._valkey.set(stats_key(event.id), json.dumps(body), ex=STATS_TTL)

"""Background service that sends each relay channel message to the game chat.

discord-utils publishes a linked member's message on Valkey `foundry:discord_chat`.
This service shows it in the game as `[Discord] RSN: text` through the OSRSClans
broadcast route, to every clan member online with the ClanSocket plugin.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from datetime import UTC, datetime
from typing import Any

from loguru import logger
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from app.db.models import Metric
from app.services.discord_game_lines import (
    SPACEBAR_SENDER,
    discord_line,
    spacebar_notice,
)
from app.services.osrsclans.clan_broadcast import broadcast_line

CHANNEL = "foundry:discord_chat"
# Each gunicorn worker receives every pubsub message. Only the worker that sets
# this key sends the line, or the game shows it once per worker.
SENT_KEY = "foundry:discord_chat:sent:{message_id}"
SENT_TTL_SECONDS = 300


class DiscordChatService:
    """Subscribes to Valkey pubsub and sends each relay message to the game chat."""

    def __init__(
        self,
        valkey_uri: str,
        valkey: Valkey,
        session_factory: async_sessionmaker[AsyncSession] | None,
    ) -> None:
        self._valkey_uri = valkey_uri
        self._valkey = valkey
        self._session_factory = session_factory
        self._task: asyncio.Task[None] | None = None
        self._spacebar: dict[int, int] = {}

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        self._task = asyncio.create_task(self._run(), name="discord-chat-subscriber")
        logger.info("DiscordChatService started")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        logger.info("DiscordChatService stopped")

    async def _run(self) -> None:
        while True:
            sub = Valkey.from_url(self._valkey_uri, socket_timeout=None)
            try:
                async with sub.pubsub() as ps:
                    await ps.subscribe(CHANNEL)
                    logger.info("DiscordChatService: subscribed to {}", CHANNEL)
                    async for raw in ps.listen():
                        if raw["type"] == "message":
                            await self._relay_isolated(raw["data"])
            except asyncio.CancelledError:
                logger.info("DiscordChatService: shutting down")
                await sub.aclose()
                return
            except Exception as exc:
                logger.warning(
                    "DiscordChatService: connection lost ({}), reconnecting in 5s", exc
                )
                await sub.aclose()
                await asyncio.sleep(5)

    async def _relay_isolated(self, raw: bytes | str) -> None:
        """Send one message; a failure logs its cause and the next message still goes."""
        try:
            await self._relay(json.loads(raw))
        except Exception:
            logger.exception("DiscordChatService: message not sent to the game")

    async def _relay(self, data: dict[str, Any]) -> None:
        guild_id = int(data.get("guild_id") or 0)
        sender: str = data["sender"]
        text: str = data["message"]
        before = self._spacebar.get(guild_id, 0)
        count = before + 1 if not text.strip() else 0
        self._spacebar[guild_id] = count
        if not await self._claim(int(data["message_id"])):
            return
        reached = await broadcast_line(discord_line(sender, text))
        logger.info("DiscordChatService: {} -> {} plugin(s)", sender, reached)
        notice = spacebar_notice(before, count)
        if notice:
            await broadcast_line(discord_line(SPACEBAR_SENDER, notice))
        if count >= 2:
            await self._record_spacebar(guild_id, count)

    async def _claim(self, message_id: int) -> bool:
        key = SENT_KEY.format(message_id=message_id)
        return bool(await self._valkey.set(key, "1", nx=True, ex=SENT_TTL_SECONDS))

    async def _record_spacebar(self, guild_id: int, count: int) -> None:
        if self._session_factory is None:
            return
        now = datetime.now(UTC)
        stmt = (
            pg_insert(Metric)
            .values(
                id=f"longest_spacebar_check_{guild_id}",
                count=count,
                achieved_at=now,
                last_updated=now,
            )
            .on_conflict_do_update(
                index_elements=["id"],
                set_={"count": count, "last_updated": now},
                where=Metric.count < count,
            )
        )
        async with self._session_factory() as session:
            await session.execute(stmt)
            await session.commit()

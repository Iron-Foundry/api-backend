"""The Valkey listener of the competition schedule: poll posted and poll result messages."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from loguru import logger
from valkey.asyncio import Valkey

from ._runs import RunSteps
from ._state import CH_POLL_POSTED, CH_POLL_RESULT, VALKEY_URI
from .repository import get_run, update_run


class SubscriberSteps(RunSteps):
    async def _subscriber_loop(self) -> None:
        while True:
            client: Valkey = Valkey.from_url(VALKEY_URI, socket_timeout=None)
            try:
                async with client.pubsub() as ps:
                    await ps.subscribe(CH_POLL_POSTED, CH_POLL_RESULT)
                    logger.info(
                        "CompetitionScheduleService: subscribed to Valkey channels"
                    )
                    async for raw in ps.listen():
                        if raw["type"] != "message":
                            continue
                        try:
                            data = json.loads(raw["data"])
                            channel = raw["channel"]
                            if isinstance(channel, bytes):
                                channel = channel.decode()
                            if channel == CH_POLL_POSTED:
                                await self._handle_poll_posted(data)
                            elif channel == CH_POLL_RESULT:
                                await self._handle_poll_result(data)
                        except Exception as exc:
                            logger.warning(
                                "CompetitionScheduleService subscriber error: {}", exc
                            )
            except asyncio.CancelledError:
                logger.info("CompetitionScheduleService: subscriber shutting down")
                await client.aclose()
                return
            except Exception as exc:
                logger.warning(
                    "CompetitionScheduleService: subscriber lost connection ({}), reconnecting in 5s",
                    exc,
                )
                await client.aclose()
                await asyncio.sleep(5)

    async def _handle_poll_posted(self, data: dict[str, Any]) -> None:
        run_id = data.get("run_id")
        msg_id = data.get("discord_poll_message_id")
        channel_id = data.get("discord_poll_channel_id")
        if not run_id or self._session_factory is None:
            return
        async with self._session_factory() as session:
            run = await get_run(session, run_id)
            if run:
                await update_run(
                    session,
                    run,
                    discord_poll_message_id=msg_id,
                    discord_poll_channel_id=channel_id,
                )
                await session.commit()

    async def _handle_poll_result(self, data: dict[str, Any]) -> None:
        run_id = data.get("run_id")
        if not run_id or self._session_factory is None:
            return
        skipped = data.get("skipped", False)
        winning_metric = data.get("winning_metric")
        async with self._session_factory() as session:
            run = await get_run(session, run_id)
            if not run or run.status not in ("poll_active", "pending_poll"):
                return
            if skipped:
                await update_run(session, run, status="skipped")
                await self._refund_run(session, run)
                logger.info(
                    "CompetitionScheduleService: run {} skipped (no votes)", run_id
                )
            else:
                await update_run(
                    session,
                    run,
                    status="competition_pending",
                    winning_metric=winning_metric,
                )
                logger.info(
                    "CompetitionScheduleService: run {} poll resolved -> metric={}",
                    run_id,
                    winning_metric,
                )
            await session.commit()

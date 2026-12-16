from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.dependencies import get_session, get_valkey, verify_clan
from app.models.clan_chat import ClanChatPayload
from app.services.ccingest_metrics import collector as ccingest_collector
from app.services.dispatcher import is_duplicate

from ._helpers import clan_matches
from .account_links import link_event_accounts
from .clan_chat_intake import handle_broadcast, relay_chat

router = APIRouter()


@router.post("/ccingest")
async def ingest_chat(
    payloads: list[ClanChatPayload],
    clan: dict[str, Any] = Depends(verify_clan),
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> dict[str, Any]:
    """Receive a batch of clan chat messages from the TrackScape Connector plugin."""
    for payload in payloads:
        if not clan_matches(payload.clan_name):
            logger.debug("Skipping payload from foreign clan {!r}", payload.clan_name)
            ccingest_collector.record("wrong_clan")
            continue

        if await is_duplicate(valkey, clan["key"], payload.sender, payload.message):
            logger.debug(
                "[{}] Duplicate payload from {}, skipping",
                clan["guild_id"],
                payload.sender,
            )
            ccingest_collector.record("duplicate")
            continue

        if payload.sender == payload.clan_name:
            await handle_broadcast(payload, clan, session, valkey)
        else:
            await relay_chat(valkey, payload)

    await link_event_accounts(session)
    await session.commit()
    return {"ok": True, "processed": len(payloads)}

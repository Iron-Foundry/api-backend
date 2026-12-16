from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from osrsclans.destinations import (
    DELIVERY_HEADER,
    SIGNATURE_HEADER,
    TIMESTAMP_HEADER,
)
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.dependencies import get_session, get_valkey
from app.routers.events.account_links import link_event_accounts
from app.routers.frenzy._clansocket_accounts import rsns_by_hash
from app.routers.frenzy._clansocket_intake import take_batch
from app.routers.frenzy._submission_effects import announce_new
from app.services.clansocket.batch import signed_batch
from app.services.clansocket.clan_state import note_clan_state
from app.services.clansocket.deliveries import claim_delivery
from app.services.clansocket.online import note_online
from app.services.clansocket.recent_frames import note_recent_frames
from app.services.clansocket.snapshots import note_snapshots

from ._chat import take_chat

router = APIRouter()

_BATCH_BODY = {
    "requestBody": {
        "required": True,
        "content": {
            "application/json": {
                "schema": {
                    "type": "object",
                    "required": ["events"],
                    "properties": {"events": {"type": "array", "items": {}}},
                }
            }
        },
    }
}


class ClansocketBatchOut(BaseModel):
    """What one ClanSocket batch added."""

    model_config = ConfigDict(extra="forbid")

    duplicate: bool
    submissions: int
    chat_lines: int


@router.post(
    "/batches",
    summary="Take a ClanSocket batch from OSRSClans",
    response_model=ClansocketBatchOut,
    openapi_extra=_BATCH_BODY,
    responses={
        400: {"description": f"The batch has no `{DELIVERY_HEADER}` header."},
        401: {
            "description": (
                f"`{SIGNATURE_HEADER}` does not match the destination secret, "
                f"or `{TIMESTAMP_HEADER}` is more than five minutes old."
            )
        },
        422: {"description": "The body has no `events` list."},
    },
)
async def take_clansocket_batch(
    request: Request,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> ClansocketBatchOut:
    """Take a signed OSRSClans batch for the clan feed and for frenzy.

    A `clan_roster` frame sets the rank each member's chat line carries, and an
    `identity` frame marks its world as a league world or not. A clan `chat`
    broadcast is stored as a clan event, and a member's line goes to the Discord
    relay. A line that several members send counts once. Each drop that
    matches a frenzy card becomes an item submission, as the frenzy intake
    describes. A frame the client models refuse is logged and skipped. A retried
    delivery adds nothing.
    """
    batch = signed_batch(await request.body(), request.headers)
    delivery_id = request.headers.get(DELIVERY_HEADER)
    if not delivery_id:
        raise HTTPException(400, f"The batch has no {DELIVERY_HEADER} header.")
    if not await claim_delivery(session, delivery_id, datetime.now(UTC)):
        await session.commit()
        return ClansocketBatchOut(duplicate=True, submissions=0, chat_lines=0)
    await note_clan_state(valkey, batch.frames)
    await note_online(valkey, batch.frames)
    taken = await take_batch(session, batch, datetime.now(UTC))
    hashes = {f.account_hash for f in batch.frames if f.account_hash}
    await note_recent_frames(valkey, batch.frames, await rsns_by_hash(session, hashes))
    await note_snapshots(session, batch.frames)
    chat_lines = await take_chat(session, valkey, batch.frames)
    await link_event_accounts(session)
    await session.commit()
    await announce_new(session, valkey, taken.submissions, in_game=True)
    return ClansocketBatchOut(
        duplicate=False, submissions=len(taken.submissions), chat_lines=chat_lines
    )

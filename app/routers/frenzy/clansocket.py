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

from ._clansocket_batch import signed_batch
from ._clansocket_intake import take_batch
from ._submission_effects import announce_new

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


@router.post(
    "/clansocket/batches",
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
    """Store each drop of a signed OSRSClans batch as a frenzy item submission.

    A drop whose item and source match a card is approved when the event trusts
    `clansocket`. A drop whose item matches a card under another source waits
    for staff review. A frame's `member`, an `identity` event, or the clan's
    proven members on OSRSClans name the account. A card drop from an account
    with no name yet waits until one names it. A frame the client models refuse
    is logged and skipped, and an `identity` frame among them still names its
    account. A
    retried delivery adds nothing. Each event that gains a
    submission redraws its Discord standings card and posts to its feed webhook.
    An approved drop is announced to the clan in game, and a held one goes to
    the player alone.
    """
    batch = signed_batch(await request.body(), request.headers)
    delivery_id = request.headers.get(DELIVERY_HEADER)
    if not delivery_id:
        raise HTTPException(400, f"The batch has no {DELIVERY_HEADER} header.")
    taken = await take_batch(session, delivery_id, batch, datetime.now(UTC))
    await session.commit()
    if taken is None:
        return ClansocketBatchOut(duplicate=True, submissions=0)
    await announce_new(session, valkey, taken.submissions, in_game=True)
    return ClansocketBatchOut(duplicate=False, submissions=len(taken.submissions))

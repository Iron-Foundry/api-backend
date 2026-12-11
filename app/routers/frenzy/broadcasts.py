"""The staff route that shows a typed message in the game chat of every clan member online."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from loguru import logger
from pydantic import BaseModel, ConfigDict, Field

from app.dependencies import get_current_user
from app.services.osrsclans.clan_broadcast import broadcast_line
from app.services.osrsclans.client import OsrsClansError
from app.services.page_permissions import require_page_permission

from ._submission_notice import LINE_CHARS

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


class BroadcastBody(BaseModel):
    """The words to show, as written."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=LINE_CHARS)


class BroadcastOut(BaseModel):
    """How many plugins showed the message. 0 means nobody was online with ClanSocket."""

    delivered: int


@router.post("/broadcasts", response_model=BroadcastOut)
async def send_broadcast(
    body: BroadcastBody,
    _perm: None = _PERM,
    user: dict[str, Any] = Depends(get_current_user),
) -> BroadcastOut:
    """Show a message in the game chat of every clan member online with ClanSocket.

    502 when OSRSClans refuses the message or cannot be reached.
    """
    message = body.message.strip()
    if not message:
        raise HTTPException(422, "The message is empty.")
    try:
        delivered = await broadcast_line(message)
    except OsrsClansError as exc:
        raise HTTPException(502, "OSRSClans did not take the broadcast.") from exc
    logger.info("Staff {} sent a game broadcast to {} plugins", user["sub"], delivered)
    return BroadcastOut(delivered=delivered)

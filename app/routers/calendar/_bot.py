"""Commands to the Discord bot, and its answer.

The bot changes the scheduled event, reports the new list, and then writes its
answer to a Valkey list. The route that sent the command waits on that list.
"""

from __future__ import annotations

import json
import os
import uuid
from typing import Any, Literal

from fastapi import HTTPException
from valkey.asyncio import Valkey

from ._events_cache import drop_events

CHANNEL = "foundry:calendar"
SITE_URL = (
    os.getenv("FRONTEND_URL", "https://ironfoundry.cc")
    .split(",")[0]
    .strip()
    .rstrip("/")
)

_KEEP_SECONDS = 60
_WAIT_SECONDS = 15
# Longer than a command can wait in the bot.
_CLAIM_SECONDS = 3600


def reply_key(request_id: str) -> str:
    return f"{CHANNEL}:reply:{request_id}"


def image_key(request_id: str) -> str:
    return f"{CHANNEL}:image:{request_id}"


def claim_key(request_id: str) -> str:
    """Whoever sets this key first decides the command: one bot, or the route."""
    return f"{CHANNEL}:claim:{request_id}"


async def _withdraw(valkey: Valkey, request_id: str) -> HTTPException:
    """Claim an unanswered command, so no bot starts it after staff try again."""
    if await valkey.set(claim_key(request_id), "route", nx=True, ex=_CLAIM_SECONDS):
        return HTTPException(
            504, "The Discord bot is busy. Nothing was changed. Try again."
        )
    return HTTPException(
        504,
        "Discord is slow and the change can still arrive. "
        "Check the calendar before you try again.",
    )


async def _read_reply(request_id: str) -> dict[str, Any] | None:
    """Wait for the bot's answer on an own connection, because the read blocks."""
    uri = os.getenv("VALKEY_URI", "redis://localhost:6379")
    client = Valkey.from_url(uri, socket_timeout=None)
    key = reply_key(request_id)
    try:
        found = await client.blpop([key], timeout=_WAIT_SECONDS)  # type: ignore[misc]
    finally:
        await client.aclose()
    return json.loads(found[1]) if found else None


async def send_command(
    valkey: Valkey,
    action: Literal["create", "edit", "cancel", "cover"],
    payload: dict[str, Any],
    image: str | None = None,
) -> str:
    """Run one change in Discord and return the event's id.

    `image` is base64. It waits in its own key, because all subscribers receive a
    pubsub message and the image can hold 10 MB.
    """
    request_id = uuid.uuid4().hex
    if image is not None:
        await valkey.set(image_key(request_id), image, ex=_KEEP_SECONDS)
    command = {"action": action, "request_id": request_id, **payload}
    if not await valkey.publish(CHANNEL, json.dumps(command)):
        raise HTTPException(503, "The Discord bot is offline. Try again later.")
    reply = await _read_reply(request_id)
    if reply is None:
        raise await _withdraw(valkey, request_id)
    if reply.get("error"):
        raise HTTPException(502, f"Discord refused the change: {reply['error']}")
    return str(reply["event_id"])


async def announce_site_change(valkey: Valkey) -> None:
    """Drop the cached list, and ask the bot to compare the site events now."""
    await drop_events(valkey)
    await valkey.publish(CHANNEL, json.dumps({"action": "refresh"}))

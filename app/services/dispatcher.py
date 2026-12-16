import hashlib
import json
from typing import Any

from valkey.asyncio import Valkey

from app.services.parser.plain_text import plain_text

STREAM_KEY = "foundry:clan_events"
_DEDUP_TTL = 60


def content_key(sender: str, message: str) -> str:
    """The dedupe key every source shares for one line: its sender and plain text."""
    sender_key = sender.replace("\xa0", " ").strip().casefold()
    fingerprint = hashlib.sha256(f"{sender_key}:{plain_text(message)}".encode())
    return f"foundry:dedup:content:{fingerprint.hexdigest()}"


async def is_duplicate(
    valkey: Valkey, verification_code: str, sender: str, message: str
) -> bool:
    """Two-stage dedup. Returns True if payload should be dropped."""
    client = hashlib.sha256(f"{verification_code}:{sender}:{message}".encode())
    client_key = f"foundry:dedup:client:{client.hexdigest()}"

    if await valkey.set(client_key, "1", nx=True, ex=_DEDUP_TTL) is None:
        return True

    return (
        await valkey.set(content_key(sender, message), "1", nx=True, ex=_DEDUP_TTL)
        is None
    )


async def publish(valkey: Valkey, event_type: str, data: dict[str, Any]) -> None:
    """Publish a clan event to the Valkey stream."""
    await valkey.xadd(STREAM_KEY, {"type": event_type, "data": json.dumps(data)})

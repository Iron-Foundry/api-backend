"""ClanSocket batch bodies in the shape OSRSClans sends, and their signed headers.

The loot event copies the OSRSClans Vorkath sample in
`osrsclans-backend/src/app/domain/clansocket_destinations/moment_samples.py`.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any

from osrsclans.destinations import (
    DELIVERY_HEADER,
    SIGNATURE_HEADER,
    TIMESTAMP_HEADER,
    batch_signature,
)

ACCOUNT_HASH = "7613459125632011223"
RECEIVED_AT = "2026-12-10T18:04:11.512000+00:00"


def identity_frame(rsn: str) -> dict[str, Any]:
    """An `identity` event that names `rsn` for `ACCOUNT_HASH`."""
    return {
        "event": "identity",
        "id": "evt-identity-1",
        "accountHash": ACCOUNT_HASH,
        "receivedAt": RECEIVED_AT,
        "data": {
            "type": "identity",
            "rsn": rsn,
            "accountHash": ACCOUNT_HASH,
            "accountType": "IRONMAN",
            "world": 330,
            "worldTypes": ["MEMBERS"],
            "pluginVersion": "1.4.0",
            "schemaVersion": 3,
            "sessionStart": "2026-12-10T17:40:02Z",
            "clanName": "Iron Foundry",
        },
    }


def member(rsn: str) -> dict[str, Any]:
    """The `member` object OSRSClans 1.15.7 puts beside `accountHash` on a frame."""
    return {"rsn": rsn, "accountType": "IRONMAN", "world": 302}


def loot_frame(
    source: str,
    items: list[tuple[int, str, int]],
    named: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """A `loot` event from `source`, with each item as (id, name, qty).

    `named` is the frame's `member` object, null when the site knows no name.
    """
    return {
        "member": named,
        "event": "loot",
        "id": "evt-loot-1",
        "accountHash": ACCOUNT_HASH,
        "receivedAt": RECEIVED_AT,
        "data": {
            "type": "loot",
            "sourceType": "NPC",
            "sourceId": 8061,
            "source": source,
            "sourceLevel": 732,
            "kc": 412,
            "items": [
                {"id": i, "qty": qty, "name": name, "price": 14000, "slot": slot}
                for slot, (i, name, qty) in enumerate(items)
            ],
        },
    }


def pet_frame(pet_name: str | None, source_name: str) -> dict[str, Any]:
    """A `pet_drop` event for `ACCOUNT_HASH`; a None `pet_name` leaves the name out."""
    data: dict[str, Any] = {
        "type": "pet_drop",
        "message": "You have a funny feeling like you're being followed.",
        "trigger": "FOLLOWING",
        "sourceName": source_name,
    }
    if pet_name is not None:
        data["petName"] = pet_name
    return {
        "member": None,
        "event": "pet_drop",
        "id": "evt-pet-1",
        "accountHash": ACCOUNT_HASH,
        "receivedAt": RECEIVED_AT,
        "data": data,
    }


def signed_request(
    frames: list[dict[str, Any]], delivery_id: str, *, signing_key: str | None = None
) -> tuple[bytes, dict[str, str]]:
    """The body and headers of one batch, signed now with the test secret."""
    body = json.dumps({"events": frames}, separators=(",", ":")).encode()
    stamp = int(time.time())
    key = signing_key or os.environ["CLANSOCKET_DESTINATION_SECRET"]
    return body, {
        "Content-Type": "application/json",
        DELIVERY_HEADER: delivery_id,
        TIMESTAMP_HEADER: str(stamp),
        SIGNATURE_HEADER: batch_signature(key, stamp, body),
    }

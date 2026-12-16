"""ClanSocket `chat` and `clan_roster` frames in the shape OSRSClans sends.

The fields follow the ClanSocket contract `contract/event-fields.json` (`chat`,
`clan_roster`) and the osrsclans 1.15.7 client models.
"""

from __future__ import annotations

from typing import Any

from app.tests._clansocket_shapes import ACCOUNT_HASH, RECEIVED_AT, identity_frame


def loot_line(item: str) -> str:
    """A loot broadcast as ClanSocket sends it, with no tags."""
    return f"Iron Ada received a drop: {item} (21,400,000 coins)."


def _frame(event: str, frame_id: str, data: dict[str, Any]) -> dict[str, Any]:
    return {
        "member": None,
        "event": event,
        "id": frame_id,
        "accountHash": ACCOUNT_HASH,
        "receivedAt": RECEIVED_AT,
        "data": {"type": event, **data},
    }


def chat_frame(
    kind: str, text: str, sender: str | None = None, world: int = 302
) -> dict[str, Any]:
    """A clan `chat` frame; `kind` is BROADCAST or MESSAGE."""
    data = {
        "channel": "CLAN",
        "kind": kind,
        "world": world,
        "senderRsn": sender,
        "text": text,
        "eventTs": 1791849684,
    }
    return _frame("chat", f"evt-chat-{kind}-{world}", data)


def roster_frame(members: list[tuple[str, str]]) -> dict[str, Any]:
    """A `clan_roster` frame with each member as (name, rank title)."""
    data = {
        "clanName": "Iron Foundry",
        "fingerprint": "7d02",
        "members": [
            {"name": name, "rank": rank, "joinedAt": "2024-03-01"}
            for name, rank in members
        ],
    }
    return _frame("clan_roster", "evt-roster-1", data)


def titles_frame(titles: list[tuple[str, int]]) -> dict[str, Any]:
    """A `clan_titles_snapshot` frame with each title as (title, numeric rank)."""
    data = {
        "clanName": "Iron Foundry",
        "fingerprint": "a91c",
        "titles": [
            {"rank": rank, "title": title, "titleId": index}
            for index, (title, rank) in enumerate(titles)
        ],
    }
    return _frame("clan_titles_snapshot", "evt-titles-1", data)


def login_frame(account_hash: str, rsn: str | None) -> dict[str, Any]:
    """A `LOGGED_IN` frame; a None `rsn` is a member who hides their presence."""
    frame = _frame(
        "login_state",
        f"evt-login-{account_hash}",
        {"state": "LOGGED_IN"},
    )
    named = {"rsn": rsn, "accountType": "IRONMAN", "world": 302} if rsn else None
    return {**frame, "accountHash": account_hash, "member": named}


def seasonal_identity(world: int) -> dict[str, Any]:
    """An `identity` frame on a league (`SEASONAL`) world."""
    frame = identity_frame("Iron Ada")
    data = {**frame["data"], "world": world, "worldTypes": ["MEMBERS", "SEASONAL"]}
    return {**frame, "data": data}

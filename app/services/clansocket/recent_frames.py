"""Each member's recent structured ClanSocket frames, kept in Valkey for 5 minutes.

discord-utils reads them when it builds the message of a clan broadcast, and takes
the facts the broadcast text lacks: the kill count, the item ids and prices, the
quest count. The key holds the member's RSN, from the frame's `member` or the
stored account.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame
from valkey.asyncio import Valkey

from .frame_member import frame_member_rsn

RECENT_KEY = "foundry:clansocket:recent:{kind}:{rsn}"
RECENT_TTL = 300
RECENT_KEEP = 20
KINDS = frozenset(
    {
        "loot",
        "pet_drop",
        "level_up",
        "quest_completed",
        "diary_completed",
        "clue_completed",
        "combat_achievement_completed",
        "collection_log_entry",
        "death",
    }
)


def rsn_key(rsn: str) -> str:
    return rsn.replace("\xa0", " ").strip().casefold()


def recent_entries(
    frames: Sequence[ClanSocketEventFrame], stored_rsns: Mapping[str, str]
) -> list[tuple[str, str]]:
    """(Valkey key, frame data as JSON) for each structured frame of a named member."""
    entries: list[tuple[str, str]] = []
    for frame in frames:
        kind = frame.event
        if kind not in KINDS:
            continue
        rsn = frame_member_rsn(frame) or stored_rsns.get(frame.account_hash or "")
        if rsn:
            key = RECENT_KEY.format(kind=kind, rsn=rsn_key(rsn))
            entries.append((key, json.dumps(frame.data.to_dict())))
    return entries


async def note_recent_frames(
    valkey: Valkey,
    frames: Sequence[ClanSocketEventFrame],
    stored_rsns: Mapping[str, str],
) -> None:
    entries = recent_entries(frames, stored_rsns)
    if not entries:
        return
    async with valkey.pipeline(transaction=False) as pipe:
        for key, value in entries:
            pipe.lpush(key, value)
            pipe.ltrim(key, 0, RECENT_KEEP - 1)
            pipe.expire(key, RECENT_TTL)
        await pipe.execute()

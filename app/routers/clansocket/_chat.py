"""The `chat` frames of a ClanSocket batch into the clan chat intake.

A `BROADCAST` frame goes to the broadcast handlers, and a `MESSAGE` frame to the
Discord relay. The dedupe key is the one `/ccingest` writes, so a line that
both TrackScape and ClanSocket send counts once.
"""

from __future__ import annotations

from collections.abc import Sequence

from osrsclans.models.chat_channel import ChatChannel
from osrsclans.models.chat_event import ChatEvent
from osrsclans.models.chat_kind import ChatKind
from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.models.clan_chat import ClanChatPayload
from app.routers.events._helpers import CLAN_NAME
from app.routers.events.clan_chat_intake import handle_broadcast, relay_chat
from app.services.clansocket.clan_state import is_league_world, rank_of
from app.services.dispatcher import is_duplicate

CLANSOCKET_CLIENT = "clansocket"
CLAN = {"guild_id": CLANSOCKET_CLIENT, "key": CLANSOCKET_CLIENT}


def clan_chat_lines(frames: Sequence[ClanSocketEventFrame]) -> list[ChatEvent]:
    return [
        f.data
        for f in frames
        if isinstance(f.data, ChatEvent) and f.data.channel == ChatChannel.CLAN
    ]


def line_sender(line: ChatEvent) -> str | None:
    """The clan for a broadcast, the member for a message; None for an unnamed message."""
    if line.kind == ChatKind.BROADCAST:
        return CLAN_NAME
    return line.sender_rsn if isinstance(line.sender_rsn, str) else None


async def _payload(valkey: Valkey, line: ChatEvent, sender: str) -> ClanChatPayload:
    rank = "" if line.kind == ChatKind.BROADCAST else await rank_of(valkey, sender)
    return ClanChatPayload(
        clan_name=CLAN_NAME,
        sender=sender,
        message=line.text,
        rank=rank,
        is_league_world=await is_league_world(valkey, line.world),
    )


async def take_chat(
    session: AsyncSession, valkey: Valkey, frames: Sequence[ClanSocketEventFrame]
) -> int:
    """Send each new clan chat line to the intake; returns how many were new."""
    taken = 0
    for line in clan_chat_lines(frames):
        sender = line_sender(line)
        if sender is None:
            continue
        if await is_duplicate(valkey, CLANSOCKET_CLIENT, sender, line.text):
            continue
        payload = await _payload(valkey, line, sender)
        if line.kind == ChatKind.BROADCAST:
            await handle_broadcast(payload, CLAN, session, valkey)
        else:
            await relay_chat(valkey, payload)
        taken += 1
    return taken

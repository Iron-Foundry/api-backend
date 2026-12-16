"""The members online with ClanSocket since the last status message, kept in Valkey.

A `login_state` frame of `LOGGED_IN` adds its account: the RSN its `member` names,
or empty for a member who hides their presence. discord-utils reads and clears the
set each time it posts the online status message.
"""

from __future__ import annotations

from collections.abc import Sequence

from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame
from osrsclans.models.login_state import LoginState
from osrsclans.models.login_state_event import LoginStateEvent
from valkey.asyncio import Valkey

from app.services.valkey_io import resolve

from .frame_member import frame_member_rsn

ONLINE_KEY = "foundry:clansocket:online"


def online_accounts(frames: Sequence[ClanSocketEventFrame]) -> dict[str, str]:
    """Each logged-in account hash mapped to its RSN, or empty when hidden."""
    online: dict[str, str] = {}
    for frame in frames:
        data = frame.data
        if (
            isinstance(data, LoginStateEvent)
            and data.state == LoginState.LOGGED_IN
            and frame.account_hash
        ):
            online[frame.account_hash] = frame_member_rsn(frame) or ""
    return online


async def note_online(valkey: Valkey, frames: Sequence[ClanSocketEventFrame]) -> None:
    online = online_accounts(frames)
    if online:
        await resolve(valkey.hset(ONLINE_KEY, mapping=online))

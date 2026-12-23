"""The members online with ClanSocket since the last status message, kept in Valkey.

An `identity` frame, or a `login_state` frame of `LOGGED_IN`, adds its account: the
RSN its `member` names, or empty for a member who hides their presence. The plugin
sends `login_state` only when the state changes, and re-sends `identity` every 800
game ticks (about 8 minutes) while logged in (ClanSocket plugin IdentityTracker,
IDENTITY_REASSERT_TICKS). So `identity` keeps a long session in each 30-minute set.
discord-utils reads and clears the set each time it posts the online status message.
"""

from __future__ import annotations

from collections.abc import Sequence

from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame
from osrsclans.models.identity_event import IdentityEvent
from osrsclans.models.login_state import LoginState
from osrsclans.models.login_state_event import LoginStateEvent
from valkey.asyncio import Valkey

from app.services.valkey_io import resolve

from .frame_member import frame_member_rsn

ONLINE_KEY = "foundry:clansocket:online"


def _is_presence(data: object) -> bool:
    if isinstance(data, IdentityEvent):
        return True
    return isinstance(data, LoginStateEvent) and data.state == LoginState.LOGGED_IN


def online_accounts(frames: Sequence[ClanSocketEventFrame]) -> dict[str, str]:
    """Each logged-in account hash mapped to its RSN, or empty when hidden."""
    online: dict[str, str] = {}
    for frame in frames:
        if _is_presence(frame.data) and frame.account_hash:
            online[frame.account_hash] = frame_member_rsn(frame) or ""
    return online


async def note_online(valkey: Valkey, frames: Sequence[ClanSocketEventFrame]) -> None:
    online = online_accounts(frames)
    if online:
        await resolve(valkey.hset(ONLINE_KEY, mapping=online))

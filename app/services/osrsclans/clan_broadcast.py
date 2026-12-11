"""Game chat lines through the OSRSClans ClanSocket broadcast route, sent with the clan token.

The route shows the text as a game message in the clan members' game chat. With
an account hash it reaches that member's plugins only. Without one it reaches
every member online with the plugin.
"""

from __future__ import annotations

import os

import httpx2
from osrsclans import ApiError, AsyncClient, UnexpectedStatus
from osrsclans.models.broadcast_in import BroadcastIn
from osrsclans.types import UNSET

from app.services.osrsclans import client as osrsclans_client
from app.services.osrsclans.client import OsrsClansError


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is not set")
    return value


def clan_token() -> str:
    """The OSRSClans clan token (Clan Owner API). A missing token fails at startup."""
    return _required("OSRSCLANS_CLAN_TOKEN")


def clan_slug() -> str:
    """The clan's OSRSClans slug. A missing slug fails at startup."""
    return _required("OSRSCLANS_CLAN_SLUG")


async def broadcast_line(message: str, account_hash: str | None = None) -> int:
    """Show one line in game, to one member or the whole clan; returns the plugins reached.

    Raises `OsrsClansError` when OSRSClans refuses or cannot be reached.
    """
    body = BroadcastIn(message=message, account_hash=account_hash or UNSET)
    async with AsyncClient(
        base_url=osrsclans_client.OSRSCLANS_URL,
        token=clan_token(),
        timeout=httpx2.Timeout(5.0),
        httpx_args={"transport": osrsclans_client._transport},
    ) as api:
        try:
            answer = await api.create_clansocket_broadcast(clan_slug(), body=body)
        except httpx2.RequestError as exc:
            raise OsrsClansError("OSRSClans is not reachable") from exc
        except (ApiError, UnexpectedStatus) as exc:
            raise OsrsClansError(f"OSRSClans refused the broadcast: {exc}") from exc
    return answer.delivered

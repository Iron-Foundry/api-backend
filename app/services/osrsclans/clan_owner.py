"""Calls to the OSRSClans Clan Owner API, sent with the clan token for the clan's slug."""

from __future__ import annotations

import os
from collections.abc import Awaitable, Callable

import httpx2
from osrsclans import ApiError, AsyncClient, UnexpectedStatus

from app.services.osrsclans import client as osrsclans_client
from app.services.osrsclans.client import OsrsClansError

type ClanOwnerCall[R] = Callable[[AsyncClient, str], Awaitable[R]]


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


async def clan_owner_send[R](call: ClanOwnerCall[R], what: str) -> R:
    """Return the answer of one Clan Owner API call, made with the clan's slug.

    Raises `OsrsClansError` when OSRSClans refuses or cannot be reached.
    """
    async with AsyncClient(
        base_url=osrsclans_client.OSRSCLANS_URL,
        token=clan_token(),
        timeout=httpx2.Timeout(5.0),
        httpx_args={"transport": osrsclans_client._transport},
    ) as api:
        try:
            return await call(api, clan_slug())
        except httpx2.RequestError as exc:
            raise OsrsClansError("OSRSClans is not reachable") from exc
        except (ApiError, UnexpectedStatus) as exc:
            raise OsrsClansError(f"OSRSClans refused the {what}: {exc}") from exc

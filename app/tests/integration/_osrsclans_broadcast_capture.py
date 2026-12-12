"""A stand-in for the OSRSClans game chat routes: it records each line and lists proven members."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import httpx2
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import ClansocketAccount
from app.services.osrsclans import client as osrsclans_client

BROADCAST_PATH = "/api/v1/clans/test-clan/clansocket/broadcasts"
MEMBERS_PATH = "/api/v1/clans/test-clan/clansocket/members"


def capture_broadcasts(
    monkeypatch: pytest.MonkeyPatch, proven: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    """The bodies sent to the broadcast route, each with its `authorization` header.

    The members route lists `proven`, account hash to RSN.
    """
    sent: list[dict[str, Any]] = []
    members = [{"accountHash": h, "rsn": rsn} for h, rsn in (proven or {}).items()]

    def answer(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == MEMBERS_PATH:
            return httpx2.Response(200, json=members)
        if request.url.path != BROADCAST_PATH:
            return httpx2.Response(404, json={})
        body = json.loads(request.content)
        sent.append({**body, "authorization": request.headers.get("authorization")})
        return httpx2.Response(200, json={"delivered": 1})

    monkeypatch.setattr(osrsclans_client, "_transport", httpx2.MockTransport(answer))
    return sent


async def seed_account(engine: AsyncEngine, account_hash: str, rsn: str) -> None:
    """A ClanSocket account hash that an `identity` event tied to the RSN."""
    async with AsyncSession(engine) as session:
        session.add(
            ClansocketAccount(
                account_hash=account_hash, rsn=rsn, seen_at=datetime.now(UTC)
            )
        )
        await session.commit()

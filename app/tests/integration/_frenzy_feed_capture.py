"""Test helpers for frenzy player submissions: a seeded proof image and a feed capture."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx2
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import Asset
from app.routers.frenzy import _feed

FEED = "https://discord.com/api/webhooks/1/feed-token"


async def seed_proof(engine: AsyncEngine, owner: int) -> str:
    """An uploaded image owned by `owner`; returns its asset id."""
    async with AsyncSession(engine) as session:
        asset = Asset(
            filename=f"{uuid.uuid4()}.png",
            original_name="drop.png",
            content_type="image/png",
            size_bytes=10,
            uploaded_by=owner,
            created_at=datetime.now(UTC),
        )
        session.add(asset)
        await session.flush()
        asset_id = str(asset.id)
        await session.commit()
    return asset_id


def capture_feed(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """The bodies the feed posts to its webhook, in order."""
    bodies: list[dict[str, Any]] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        bodies.append(json.loads(request.content))
        return httpx2.Response(204)

    monkeypatch.setattr(_feed, "_transport", httpx2.MockTransport(answer))
    return bodies


def feed_body(content: str) -> dict[str, Any]:
    return {"content": content, "allowed_mentions": {"parse": []}}

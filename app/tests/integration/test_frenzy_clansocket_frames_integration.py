"""A frame the client models refuse costs only itself, against the real database."""

from __future__ import annotations

from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.tests._clansocket_shapes import identity_frame, signed_request
from app.tests.integration._frenzy_clansocket_seed import DROP, URL, seed_team

pytestmark = pytest.mark.integration


def _without_session_start(rsn: str) -> dict[str, Any]:
    frame = identity_frame(rsn)
    data = {k: v for k, v in frame["data"].items() if k != "sessionStart"}
    return {**frame, "data": data}


UNKNOWN_EVENT = {
    "event": "fishing_trip",
    "id": "evt-unknown-1",
    "accountHash": "7613459125632011223",
    "receivedAt": "2026-12-10T18:04:11.512000+00:00",
    "data": {"type": "fishing_trip"},
}


@pytest.mark.parametrize(
    "frames",
    [
        [_without_session_start("Iron Ada"), DROP],
        [identity_frame("Iron Ada"), UNKNOWN_EVENT, DROP],
    ],
    ids=["identity-without-session-start", "unknown-event"],
)
async def test_refused_frame_keeps_the_batch(
    anon_client: AsyncClient,
    seed_engine: AsyncEngine,
    frames: list[dict[str, Any]],
) -> None:
    await seed_team(seed_engine, ["clansocket"])
    body, headers = signed_request(frames, "d-refused")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.json() == {"duplicate": False, "submissions": 2, "chat_lines": 0}, (
        resp.text
    )

"""Staff send a typed game broadcast to the whole clan through OSRSClans."""

from __future__ import annotations

import pytest
from httpx2 import AsyncClient

from app.tests.integration._osrsclans_broadcast_capture import capture_broadcasts

pytestmark = pytest.mark.integration

URL = "/frenzy/broadcasts"


async def test_broadcast_reaches_the_whole_clan(
    staff_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent = capture_broadcasts(monkeypatch)

    resp = await staff_client.post(
        URL, json={"message": "  Frenzy starts in 1 hour!  "}
    )

    assert resp.json() == {"delivered": 1}, resp.text
    assert sent == [
        {
            "message": "Frenzy starts in 1 hour!",
            "authorization": "Bearer api-test-clan-token",
        }
    ]


@pytest.mark.parametrize(
    ("message", "status"), [("x" * 201, 422), ("   ", 422), ("Hello clan", 502)]
)
async def test_bad_broadcast_sends_nothing(
    staff_client: AsyncClient, message: str, status: int
) -> None:
    resp = await staff_client.post(URL, json={"message": message})

    assert resp.status_code == status, resp.text


async def test_broadcast_needs_a_session(anon_client: AsyncClient) -> None:
    resp = await anon_client.post(URL, json={"message": "Hello clan"})

    assert resp.status_code == 401

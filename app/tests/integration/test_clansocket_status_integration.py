"""A ClanSocket batch fills the online set and the rank order, on the real stores."""

from __future__ import annotations

import os

import pytest
from httpx2 import AsyncClient
from valkey.asyncio import Valkey

from app.services.clansocket.clan_state import TITLE_RANKS_KEY
from app.services.clansocket.online import ONLINE_KEY
from app.tests._clansocket_chat_shapes import login_frame, titles_frame
from app.tests._clansocket_shapes import signed_request

pytestmark = pytest.mark.integration


async def test_batch_fills_online_and_rank_order(anon_client: AsyncClient) -> None:
    valkey = Valkey.from_url(os.environ["VALKEY_URI"])
    try:
        await valkey.delete(ONLINE_KEY, TITLE_RANKS_KEY)
        frames = [
            titles_frame([("Owner", 127), ("Sapphire", 10)]),
            login_frame("111", "Iron Ada"),
            login_frame("222", None),
        ]
        body, headers = signed_request(frames, "d-status")
        answer = await anon_client.post(
            "/clansocket/batches", content=body, headers=headers
        )
        assert answer.is_success, answer.text

        online = await valkey.hgetall(ONLINE_KEY)  # type: ignore[misc]
        order = await valkey.hgetall(TITLE_RANKS_KEY)  # type: ignore[misc]
    finally:
        await valkey.delete(ONLINE_KEY, TITLE_RANKS_KEY)
        await valkey.aclose()

    assert online == {b"111": b"Iron Ada", b"222": b""}
    assert order == {b"Owner": b"127", b"Sapphire": b"10"}

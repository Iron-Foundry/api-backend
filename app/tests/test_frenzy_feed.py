"""The frenzy feed lines and how they join into Discord messages."""

from __future__ import annotations

from collections.abc import Callable

import httpx2
import pytest
from loguru import logger

from app.routers.frenzy import _feed
from app.routers.frenzy._feed import MESSAGE_LIMIT, feed_line, feed_messages, post_feed

WEBHOOK = "https://discord.com/api/webhooks/1/secret-token"
Answer = Callable[[httpx2.Request], httpx2.Response]


def _refused(request: httpx2.Request) -> httpx2.Response:
    return httpx2.Response(401, request=request)


def _unreachable(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError("down", request=request)


@pytest.mark.parametrize(
    ("answer", "logged"),
    [
        (_refused, "Frenzy feed webhook answered 401"),
        (_unreachable, "Frenzy feed webhook failed: ConnectError"),
    ],
)
async def test_failed_post_logs_no_token(
    monkeypatch: pytest.MonkeyPatch, answer: Answer, logged: str
) -> None:
    monkeypatch.setattr(_feed, "_transport", httpx2.MockTransport(answer))
    lines: list[str] = []
    sink = logger.add(lines.append, format="{message}")
    try:
        await post_feed(WEBHOOK, ["**Sent** · Iron Ada (Anvil) · **Wintertodt**: 85"])
    finally:
        logger.remove(sink)

    assert [line.strip() for line in lines] == [logged]
    assert "secret-token" not in "".join(lines)


def test_feed_line_escapes_names() -> None:
    line = feed_line("Sent", "Iron_Ada", "*Anvil*", "**Wintertodt**: 85")
    assert line == r"**Sent** · Iron\_Ada (\*Anvil\*) · **Wintertodt**: 85"


def test_messages_split_at_the_discord_limit() -> None:
    lines = ["x" * 900, "y" * 900, "z" * 900]

    messages = feed_messages(lines)

    assert messages == ["x" * 900 + "\n" + "y" * 900, "z" * 900]
    assert all(len(m) <= MESSAGE_LIMIT for m in messages)

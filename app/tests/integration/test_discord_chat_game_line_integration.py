"""A relay channel message reaches the OSRSClans broadcast route as a [Discord] line."""

from __future__ import annotations

import json
import secrets

import pytest
from valkey.asyncio import Valkey

from app.services.discord_chat import DiscordChatService
from app.tests.integration._osrsclans_broadcast_capture import capture_broadcasts

pytestmark = pytest.mark.integration

TAG = "[<col=0000ff>Discord</col>]"


def _payload(text: str) -> str:
    message_id = secrets.randbits(62)
    return json.dumps(
        {"sender": "Iron Ada", "message": text, "guild_id": 1, "message_id": message_id}
    )


@pytest.mark.parametrize(
    ("texts", "lines"),
    [
        (["cox at 8?"], [f"{TAG} Iron Ada: cox at 8?"]),
        (
            ["", ""],
            [
                f"{TAG} Iron Ada: ",
                f"{TAG} Iron Ada: ",
                f"{TAG} System: Spacebar check started!",
            ],
        ),
    ],
    ids=["text", "spacebar"],
)
async def test_three_workers_send_each_line_once(
    monkeypatch: pytest.MonkeyPatch,
    _env: dict[str, str],
    texts: list[str],
    lines: list[str],
) -> None:
    sent = capture_broadcasts(monkeypatch)
    valkey = Valkey.from_url(_env["valkey_uri"])
    workers = [DiscordChatService(_env["valkey_uri"], valkey, None) for _ in range(3)]
    try:
        for payload in [_payload(text) for text in texts]:
            for worker in workers:
                await worker._relay_isolated(payload)
    finally:
        await valkey.aclose()

    assert [(body["message"], body.get("accountHash")) for body in sent] == [
        (line, None) for line in lines
    ]

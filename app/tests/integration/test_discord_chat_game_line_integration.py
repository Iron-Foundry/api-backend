"""A relay channel message reaches the OSRSClans broadcast route as a [Discord] line."""

from __future__ import annotations

import json

import pytest

from app.services.discord_chat import DiscordChatService
from app.tests.integration._osrsclans_broadcast_capture import capture_broadcasts

pytestmark = pytest.mark.integration


async def test_relay_message_goes_to_the_clan(monkeypatch: pytest.MonkeyPatch) -> None:
    sent = capture_broadcasts(monkeypatch)
    service = DiscordChatService("redis://unused", None)
    message = {"sender": "Iron Ada", "message": "cox at 8?", "guild_id": 1}

    await service._relay_isolated(json.dumps(message))

    assert [(body["message"], body.get("accountHash")) for body in sent] == [
        ("[<col=5865f2>Discord</col>] Iron Ada: cox at 8?", None)
    ]

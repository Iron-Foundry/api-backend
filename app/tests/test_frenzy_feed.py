"""The frenzy feed lines and how they join into Discord messages."""

from __future__ import annotations

from app.routers.frenzy._feed import MESSAGE_LIMIT, feed_line, feed_messages


def test_feed_line_escapes_names() -> None:
    line = feed_line("Sent", "Iron_Ada", "*Anvil*", "**Wintertodt**: 85")
    assert line == r"**Sent** · Iron\_Ada (\*Anvil\*) · **Wintertodt**: 85"


def test_messages_split_at_the_discord_limit() -> None:
    lines = ["x" * 900, "y" * 900, "z" * 900]

    messages = feed_messages(lines)

    assert messages == ["x" * 900 + "\n" + "y" * 900, "z" * 900]
    assert all(len(m) <= MESSAGE_LIMIT for m in messages)

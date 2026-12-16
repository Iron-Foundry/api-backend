"""The game chat lines a relay channel message becomes, sent through the OSRSClans broadcast route.

The plugin shows the text with the game's formatting tags, so a member's `<` and
`>` go in as the game's escapes and cannot open a tag. Text with no tag shows white.
"""

from __future__ import annotations

DISCORD_TAG = "[<col=5865f2>Discord</col>]"
SPACEBAR_SENDER = "System"


_ESCAPES = str.maketrans({"<": "<lt>", ">": "<gt>"})


def escaped(text: str) -> str:
    return text.translate(_ESCAPES)


def discord_line(sender: str, text: str) -> str:
    """`[Discord] RSN: text`, with Discord in blurple and the rest white."""
    return f"{DISCORD_TAG} {escaped(sender)}: {escaped(text)}"


def spacebar_notice(count_before: int, count: int) -> str | None:
    """The system line for a run of empty messages, or None when nothing changes.

    `count` is the run length after this message, 0 when it had text.
    """
    if count == 2:
        return "Spacebar check started!"
    if count > 2:
        return f"Spacebar check: {count}"
    if count == 0 and count_before >= 2:
        return f"Spacebar check failed at {count_before}!"
    return None

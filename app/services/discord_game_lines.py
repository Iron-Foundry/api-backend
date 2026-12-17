"""The game chat lines a relay channel message becomes, sent through the OSRSClans broadcast route.

The plugin shows the text with the game's formatting tags, so a member's `<` and
`>` go in as the game's escapes and cannot open a tag. Text with no tag shows white.
"""

from __future__ import annotations

import re

# The client's clan name colour on the opaque chatbox: `[proc,rebuildchatbox]`.
CLAN_NAME_BLUE = "0000ff"
DISCORD_TAG = f"[<col={CLAN_NAME_BLUE}>Discord</col>]"
SPACEBAR_SENDER = "System"
LINK_TAG = "<col={colour}><u>{domain} #chatscape</u></col>"
_LINK = re.compile(
    r"https?://([a-z0-9-]+(?:\.[a-z0-9-]+)+)(?:\S*[^\s.,!?;:)])?", re.IGNORECASE
)


_ESCAPES = str.maketrans({"<": "<lt>", ">": "<gt>"})


def escaped(text: str) -> str:
    return text.translate(_ESCAPES)


def linked(text: str) -> str:
    """The text escaped, with each http or https link shown as its domain only."""
    parts: list[str] = []
    end = 0
    for link in _LINK.finditer(text):
        domain = link[1].lower()
        parts.append(escaped(text[end : link.start()]))
        parts.append(LINK_TAG.format(colour=CLAN_NAME_BLUE, domain=domain))
        end = link.end()
    parts.append(escaped(text[end:]))
    return "".join(parts)


def discord_line(sender: str, text: str) -> str:
    """`[Discord] RSN: text`, with Discord in the clan name blue and the rest white."""
    return f"{DISCORD_TAG} {escaped(sender)}: {linked(text)}"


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

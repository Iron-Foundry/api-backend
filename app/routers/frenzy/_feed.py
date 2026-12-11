"""The frenzy feed: one line per sent, approved or rejected submission, to a Discord webhook."""

from __future__ import annotations

import re

import httpx2
from loguru import logger

WEBHOOK_PATTERN = (
    r"^https://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/webhooks/\d+/[\w-]+$"
)
# Discord refuses a message over 2000 characters.
MESSAGE_LIMIT = 2000
_MARKDOWN = re.compile(r"([\\*_~|`>])")

_transport: httpx2.AsyncBaseTransport | None = None


def plain(text: str) -> str:
    """Text with Discord markdown characters escaped."""
    return _MARKDOWN.sub(r"\\\1", text)


def feed_line(word: str, player: str, team: str, claim: str) -> str:
    """One feed line, such as `**Sent** · Iron Ada (Anvil) · **Tanzanite fang** from Zulrah`."""
    return f"**{word}** · {plain(player)} ({plain(team)}) · {claim}"


def feed_messages(lines: list[str]) -> list[str]:
    """The lines joined into as few messages as Discord takes."""
    messages: list[str] = []
    current = ""
    for line in lines:
        line = line[:MESSAGE_LIMIT]
        if current and len(current) + 1 + len(line) > MESSAGE_LIMIT:
            messages.append(current)
            current = ""
        current = f"{current}\n{line}" if current else line
    return [*messages, current] if current else messages


async def post_feed(url: str | None, lines: list[str]) -> None:
    """Post the lines to the event's webhook. An event without one posts nothing."""
    if not url or not lines:
        return
    async with httpx2.AsyncClient(transport=_transport, timeout=5.0) as client:
        for message in feed_messages(lines):
            body = {"content": message, "allowed_mentions": {"parse": []}}
            # The submission is stored and counted. A lost feed line must not undo it.
            # The error text holds the webhook address and its token, so it is not logged.
            try:
                (await client.post(url, json=body)).raise_for_status()
            except httpx2.HTTPStatusError as exc:
                logger.warning(
                    "Frenzy feed webhook answered {}", exc.response.status_code
                )
                return
            except httpx2.HTTPError as exc:
                logger.warning("Frenzy feed webhook failed: {}", type(exc).__name__)
                return

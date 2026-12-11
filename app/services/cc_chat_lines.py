"""The frames the clan chat plugin shows, and the line length its chat box takes."""

from __future__ import annotations

import json


def _sanitize(text: str) -> str:
    return text.replace("`", "")


def chat_frame(sender: str, message: str, rank: str | None = None) -> str:
    """One frame the plugin adds to the player's clan chat box, as given."""
    return json.dumps(
        {
            "message_type": "ToClanChat",
            "message": {"sender": sender, "rank": rank, "message": message},
        }
    )


def wrap_message(sender: str, message: str, rank: str | None = None) -> str:
    """A chat frame with backticks taken out of each part."""
    return chat_frame(
        _sanitize(sender), _sanitize(message), _sanitize(rank) if rank else rank
    )


def split_message(text: str, max_len: int = 78) -> list[str]:
    if len(text) <= max_len:
        return [text]
    chunks: list[str] = []
    remaining = text
    content_max = max_len - 2
    while len(remaining) > max_len:
        split_at = content_max
        if split_at < len(remaining) and remaining[split_at] not in (" ", "\t"):
            boundary = remaining.rfind(" ", 0, split_at)
            if boundary > 0:
                split_at = boundary
        chunks.append(remaining[:split_at].rstrip() + "->")
        remaining = remaining[split_at:].lstrip(" \t")
    chunks.append(remaining)
    return chunks

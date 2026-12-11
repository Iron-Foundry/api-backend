"""Whether a moment falls inside a frenzy event's start and end."""

from __future__ import annotations

from datetime import datetime


def is_in_window(
    starts_at: datetime | None, ends_at: datetime | None, at: datetime
) -> bool:
    """True when `at` is inside the start and the end, where they are set."""
    if starts_at is not None and at < starts_at:
        return False
    return ends_at is None or at <= ends_at

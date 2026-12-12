"""Competition cache helpers for the WOM handler."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any


@dataclass
class _CachedComp:
    data: dict[str, Any]
    starts_at: datetime
    ends_at: datetime
    expires_at: datetime | None  # None = infinite TTL (finished or upcoming)


def _comp_status(entry: _CachedComp) -> str:
    now = datetime.now(UTC)
    if now < entry.starts_at:
        return "upcoming"
    if now <= entry.ends_at:
        return "ongoing"
    return "finished"


def _ttl_for(now: datetime, starts_at: datetime, ends_at: datetime) -> datetime | None:
    if now > ends_at:
        return None  # finished - cache forever
    if now >= starts_at:
        return now + timedelta(minutes=30)  # ongoing - read WOM at most every 30 min
    return None  # upcoming - no expiry


def parse_dt(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))

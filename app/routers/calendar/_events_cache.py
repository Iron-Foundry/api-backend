"""The shared copy of the event list, one per version.

A worker can read the old rows, wait, and save its list after another worker has
changed an event. That list goes under the version it was read at, and no request
reads an old version.
"""

from __future__ import annotations

from valkey.asyncio import Valkey

from .schemas import CalendarEvents

_VERSION_KEY = "calendar:events:version"
_KEEP_SECONDS = 60


def _key(version: int) -> str:
    return f"calendar:events:{version}"


async def read_version(valkey: Valkey) -> int:
    """The version to read and save at. Read it before the rows."""
    return int(await valkey.get(_VERSION_KEY) or 0)


async def read_events(valkey: Valkey, version: int) -> CalendarEvents | None:
    cached = await valkey.get(_key(version))
    return CalendarEvents.model_validate_json(cached) if cached else None


async def save_events(valkey: Valkey, version: int, events: CalendarEvents) -> None:
    await valkey.set(_key(version), events.model_dump_json(), ex=_KEEP_SECONDS)


async def drop_events(valkey: Valkey) -> None:
    """Start a new version. Call it after the commit."""
    await valkey.incr(_VERSION_KEY)

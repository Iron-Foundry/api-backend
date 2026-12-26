"""The stored copy of the Discord server's scheduled events."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, or_, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DiscordEvent

from .schemas import DiscordEventReport


def _row(event: DiscordEventReport) -> dict[str, Any]:
    return {
        **event.model_dump(),
        "id": int(event.id),
        "channel_id": int(event.channel_id) if event.channel_id else None,
    }


async def store_report(
    session: AsyncSession, events: list[DiscordEventReport], now: datetime
) -> None:
    """Make the stored events equal to the report. The caller commits.

    Discord drops an event from its list when it ends and when someone cancels it.
    An event that has started stays here as a past event. One that has not started
    is deleted.
    """
    rows = [_row(event) for event in events]
    if rows:
        statement = pg_insert(DiscordEvent).values(rows)
        await session.execute(
            statement.on_conflict_do_update(
                index_elements=["id"],
                set_={
                    name: statement.excluded[name] for name in rows[0] if name != "id"
                },
            )
        )
    is_missing = DiscordEvent.id.not_in([row["id"] for row in rows])
    await session.execute(
        delete(DiscordEvent).where(is_missing, DiscordEvent.starts_at > now)
    )
    await session.execute(
        update(DiscordEvent)
        .where(
            is_missing, or_(DiscordEvent.ends_at.is_(None), DiscordEvent.ends_at > now)
        )
        .values(ends_at=func.greatest(DiscordEvent.starts_at, now))
    )

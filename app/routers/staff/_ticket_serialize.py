from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Ticket, User

from ._transcript_entries import load_bot_authors

_BOGUS_DATE = date(2026, 4, 14)


def _is_bogus(created_at: datetime | None) -> bool:
    return created_at is not None and created_at.astimezone(UTC).date() == _BOGUS_DATE


async def _load_user_map(ids: set[int], session: AsyncSession) -> dict[int, Any]:
    if not ids:
        return {}
    rows = await session.execute(
        select(
            User.discord_user_id,
            User.discord_username,
            User.rsn,
            User.discord_avatar_url,
        ).where(User.discord_user_id.in_(ids))
    )
    return {row.discord_user_id: row for row in rows}


def _staff_ref(
    user_id: int | None, user_map: dict[int, Any], bots: dict[int, dict[str, Any]]
) -> dict[str, Any] | None:
    if user_id is None:
        return None
    if bot := bots.get(user_id):
        return {"id": user_id, **bot, "is_bot": True}
    u = user_map.get(user_id)
    return {
        "id": user_id,
        "display_name": (u.rsn or u.discord_username) if u else str(user_id),
        "avatar_url": u.discord_avatar_url if u else None,
        "is_bot": False,
    }


def _staff_ids(row: Ticket) -> set[int]:
    closer = set() if row.closed_by_id is None else {row.closed_by_id}
    return closer | set(row.participants or [])


async def _load_bots(
    ticket_rows: list[Ticket], user_map: dict[int, Any], session: AsyncSession
) -> dict[int, dict[str, Any]]:
    """Look up staff ids without an account: the bot closes idle tickets as itself."""
    unknown = {
        row.ticket_id: ids
        for row in ticket_rows
        if (ids := _staff_ids(row) - user_map.keys())
    }
    return await load_bot_authors(set(unknown), set().union(*unknown.values()), session)


async def _load_transcript_timestamps(
    ticket_rows: list[Ticket], session: AsyncSession
) -> dict[int, dict[str, str | None]]:
    needs = {
        row.ticket_id
        for row in ticket_rows
        if (row.status == "closed" and row.closed_at is None)
        or _is_bogus(row.created_at)
    }
    if not needs:
        return {}
    ts_rows = await session.execute(
        text(
            "SELECT ticket_id,"
            " entries->0->>'timestamp' AS first_ts,"
            " entries->-1->>'timestamp' AS last_ts"
            " FROM transcripts WHERE ticket_id = ANY(:ids)"
        ),
        {"ids": list(needs)},
    )
    return {
        r.ticket_id: {"first_ts": r.first_ts, "last_ts": r.last_ts} for r in ts_rows
    }


async def serialize_tickets(
    ticket_rows: list[Ticket], session: AsyncSession
) -> list[dict[str, Any]]:
    """Resolve staff identities and transcript-derived timestamps for tickets."""
    staff_ids: set[int] = set()
    for row in ticket_rows:
        staff_ids |= {row.creator_id} | _staff_ids(row)

    user_map = await _load_user_map(staff_ids, session)
    bots = await _load_bots(ticket_rows, user_map, session)
    transcript_ts_map = await _load_transcript_timestamps(ticket_rows, session)

    tickets: list[dict[str, Any]] = []
    for row in ticket_rows:
        creator = user_map.get(row.creator_id)
        td = transcript_ts_map.get(row.ticket_id, {})
        created_at = (
            td.get("first_ts") or row.created_at.isoformat()
            if _is_bogus(row.created_at)
            else (row.created_at.isoformat() if row.created_at else None)
        )
        tickets.append(
            {
                "ticket_id": row.ticket_id,
                "guild_id": row.guild_id,
                "ticket_type": row.ticket_type,
                "status": row.status,
                "created_at": created_at,
                "closed_at": row.closed_at.isoformat()
                if row.closed_at
                else td.get("last_ts"),
                "last_message_at": row.last_message_at.isoformat()
                if row.last_message_at
                else None,
                "first_staff_response_at": row.first_staff_response_at.isoformat()
                if row.first_staff_response_at
                else None,
                "creator": {
                    "id": row.creator_id,
                    "display_name": row.creator_name,
                    "avatar_url": creator.discord_avatar_url if creator else None,
                    "rsn": creator.rsn if creator else None,
                },
                "closed_by": _staff_ref(row.closed_by_id, user_map, bots),
                "participants": [
                    ref
                    for sid in (row.participants or [])
                    if (ref := _staff_ref(sid, user_map, bots)) is not None
                ],
                "close_reason": row.close_reason,
                "staff_note": row.staff_note,
            }
        )
    return tickets

from __future__ import annotations

from typing import Any

from sqlalchemy import ColumnElement, String, case, cast, exists, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Ticket, Transcript, User

# discord-server stores a whole transcript object; rows older than that hold the
# bare list of entries.
_entries = case(
    (
        func.jsonb_typeof(Transcript.entries) == "object",
        func.jsonb_extract_path(Transcript.entries, "entries"),
    ),
    else_=Transcript.entries,
)


def _unnested_entry() -> Any:
    return func.jsonb_array_elements(_entries, type_=JSONB).column_valued(
        "entry", joins_implicitly=True
    )


def ticket_matches(term: str) -> ColumnElement[bool]:
    """Match the ticket number, type, creator or the words of its transcript."""
    entry = _unnested_entry()
    said = exists(
        select(Transcript.ticket_id).where(
            Transcript.ticket_id == Ticket.ticket_id,
            entry["content"].astext.icontains(term, autoescape=True),
        )
    )
    creators = select(User.discord_user_id).where(
        User.rsn.icontains(term, autoescape=True)
    )
    type_label = func.replace(Ticket.ticket_type, "_", " ")
    return or_(
        cast(Ticket.ticket_id, String).contains(term, autoescape=True),
        Ticket.ticket_type.icontains(term, autoescape=True),
        type_label.icontains(term, autoescape=True),
        Ticket.creator_name.icontains(term, autoescape=True),
        Ticket.creator_id.in_(creators),
        said,
    )


async def load_bot_authors(
    ticket_ids: set[int], author_ids: set[int], session: AsyncSession
) -> dict[int, dict[str, Any]]:
    """Return which of the authors are bots, with the name each one posts under."""
    if not ticket_ids or not author_ids:
        return {}
    entry = _unnested_entry()
    author_id = entry["author_id"].astext
    rows = await session.execute(
        select(
            author_id.label("author_id"),
            entry["author_display_name"].astext.label("display_name"),
            entry["author_avatar_url"].astext.label("avatar_url"),
        )
        # Postgres refuses the unnest unless its table stands before it in FROM.
        .select_from(Transcript)
        .distinct()
        .where(
            Transcript.ticket_id.in_(ticket_ids),
            entry["author_is_bot"].astext == "true",
            author_id.in_([str(one) for one in author_ids]),
        )
    )
    return {
        int(row.author_id): {
            "display_name": row.display_name,
            "avatar_url": row.avatar_url,
        }
        for row in rows
    }

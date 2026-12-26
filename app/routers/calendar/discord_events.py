"""Staff routes that create, edit and cancel a Discord event."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import DiscordEvent
from app.dependencies import get_current_user, get_session, get_valkey
from app.docs import responses
from app.services.page_permissions import require_page_permission

from ._bot import SITE_URL, send_command
from ._events_cache import drop_events
from .schemas import DiscordEventBody

router = APIRouter(prefix="/discord-events", responses=responses.AUTHENTICATED_LOOKUP)


async def check_staff_event(event_id: int, session: AsyncSession) -> None:
    """Refuse an unknown event, and one the bot keeps equal to a site event."""
    event = await session.get(DiscordEvent, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    if (event.location or "").startswith(SITE_URL):
        raise HTTPException(409, "The site keeps this event. Edit it on its own page.")


def _payload(body: DiscordEventBody) -> dict[str, Any]:
    if (body.location or "").startswith(SITE_URL):
        raise HTTPException(
            422, "A page of this site cannot be the location. Link it in the text."
        )
    return {"event": body.model_dump(mode="json")}


@router.post(
    "",
    status_code=201,
    dependencies=[Depends(require_page_permission("calendar", "create"))],
)
async def create_discord_event(
    body: DiscordEventBody,
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> dict[str, str]:
    """Create the event in Discord and return its id."""
    if body.starts_at <= datetime.now(UTC):
        raise HTTPException(422, "The event must start in the future.")
    event_id = await send_command(valkey, "create", _payload(body))
    await session.execute(
        update(DiscordEvent)
        .where(DiscordEvent.id == int(event_id))
        .values(site_host_name=current_user.get("username"))
    )
    await session.commit()
    await drop_events(valkey)
    return {"id": event_id}


@router.put(
    "/{event_id}",
    status_code=204,
    dependencies=[Depends(require_page_permission("calendar", "edit"))],
)
async def edit_discord_event(
    event_id: int,
    body: DiscordEventBody,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> Response:
    """Replace the name, text, times and place of the event in Discord."""
    await check_staff_event(event_id, session)
    await send_command(valkey, "edit", {"event_id": str(event_id), **_payload(body)})
    return Response(status_code=204)


@router.delete(
    "/{event_id}",
    status_code=204,
    dependencies=[Depends(require_page_permission("calendar", "delete"))],
)
async def cancel_discord_event(
    event_id: int,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> Response:
    """Cancel an event that has not started, or end one that runs."""
    await check_staff_event(event_id, session)
    await send_command(valkey, "cancel", {"event_id": str(event_id)})
    return Response(status_code=204)

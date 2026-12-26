"""Staff routes that upload and remove the banner of an event."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import Asset, CalendarBanner, FrenzyEvent, TileRaceEvent
from app.dependencies import get_current_user, get_session, get_valkey
from app.docs import responses
from app.routers.assets._shared import MAX_IMAGE_BYTES
from app.routers.assets._store import remove_asset, store_asset
from app.services.page_permissions import require_page_permission

from ._bot import announce_site_change, send_command
from .discord_events import check_staff_event
from .schemas import EventKind

router = APIRouter(
    prefix="/banners",
    responses=responses.AUTHENTICATED_LOOKUP,
    dependencies=[Depends(require_page_permission("calendar", "edit"))],
)

# The image types that Discord takes as a cover, with their file endings.
_TYPES = {
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
    "image/gif": {".gif"},
    "image/webp": {".webp"},
}


async def _read_image(file: UploadFile) -> bytes:
    ending = Path(file.filename or "").suffix.lower()
    if ending not in _TYPES.get(file.content_type or "", set()):
        raise HTTPException(400, "Upload a JPEG, PNG, GIF or WebP image.")
    data = await file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(400, "The image is larger than 10 MB.")
    return data


async def _check_site_event(
    kind: EventKind, event_id: int, session: AsyncSession
) -> None:
    """Competitions live at Wise Old Man, so only the other two have a row here."""
    model = {"frenzy": FrenzyEvent, "tilerace": TileRaceEvent}.get(kind)
    if model is not None and await session.get(model, event_id) is None:
        raise HTTPException(404, "Event not found")


async def _drop_banner(kind: EventKind, event_id: int, session: AsyncSession) -> bool:
    banner = await session.get(CalendarBanner, (kind, event_id))
    if banner is None:
        return False
    asset = await session.get(Asset, banner.asset_id)
    await session.delete(banner)
    await session.flush()
    if asset is not None:
        await remove_asset(session, asset)
    return True


@router.put("/{kind}/{event_id}", status_code=204)
async def upload_banner(
    kind: EventKind,
    event_id: int,
    file: UploadFile = File(...),
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> Response:
    """Set the banner. For a Discord event it becomes the cover image in Discord."""
    data = await _read_image(file)
    if kind == "discord":
        await check_staff_event(event_id, session)
        image = base64.b64encode(data).decode()
        payload = {"event_id": str(event_id), "has_image": True}
        await send_command(valkey, "cover", payload, image)
        return Response(status_code=204)
    await _check_site_event(kind, event_id, session)
    await _drop_banner(kind, event_id, session)
    asset = store_asset(
        session,
        data,
        file.filename or "banner",
        file.content_type or "",
        int(current_user["sub"]),
    )
    await session.flush()
    session.add(CalendarBanner(kind=kind, event_id=event_id, asset_id=asset.id))
    await session.commit()
    await announce_site_change(valkey)
    return Response(status_code=204)


@router.delete("/{kind}/{event_id}", status_code=204)
async def remove_banner(
    kind: EventKind,
    event_id: int,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> Response:
    """Remove the banner. A Discord event loses its cover image in Discord."""
    if kind == "discord":
        await check_staff_event(event_id, session)
        payload = {"event_id": str(event_id), "has_image": False}
        await send_command(valkey, "cover", payload)
        return Response(status_code=204)
    if not await _drop_banner(kind, event_id, session):
        raise HTTPException(404, "The event has no banner.")
    await session.commit()
    await announce_site_change(valkey)
    return Response(status_code=204)

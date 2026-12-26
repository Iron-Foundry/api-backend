"""Service-key routes for discord-server: its event reports, and the events it keeps."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import Asset, CalendarBanner
from app.dependencies import get_session, get_valkey, verify_metrics_key
from app.routers.clan.competitions import list_competitions

from ._bot import SITE_URL
from ._discord_store import store_report
from ._events_cache import drop_events
from ._site_events import site_events
from .schemas import (
    NAME_MAX,
    TEXT_MAX,
    CoverReport,
    DiscordEventsReport,
    SiteEventForDiscord,
    SiteEventsForDiscord,
)

router = APIRouter(prefix="/discord", dependencies=[Depends(verify_metrics_key)])


@router.post("/events", status_code=204)
async def record_discord_events(
    body: DiscordEventsReport,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> Response:
    """Store the full list of the server's scheduled events."""
    await store_report(session, body.events, datetime.now(UTC))
    await session.commit()
    await drop_events(valkey)
    return Response(status_code=204)


async def _banners(
    session: AsyncSession,
) -> dict[tuple[str, str], tuple[str, str | None]]:
    """The path of each banner, and the cover Discord made of it."""
    rows = await session.execute(
        select(CalendarBanner, Asset.filename).join(
            Asset, Asset.id == CalendarBanner.asset_id
        )
    )
    return {
        (banner.kind, str(banner.event_id)): (
            f"/assets/file/{name}",
            banner.discord_image_url,
        )
        for banner, name in rows.tuples()
    }


@router.get("/site-events")
async def list_site_events(
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> SiteEventsForDiscord:
    """The running and planned site events, each as its Discord event must look.

    The bot deletes its own events that are not in this list. A list without the
    competitions answers 503, so a cold cache deletes nothing.
    """
    now = datetime.now(UTC)
    competitions = await list_competitions(background_tasks, valkey)
    if not competitions:
        raise HTTPException(503, "The competitions are not loaded yet.")
    banners = await _banners(session)
    events: list[SiteEventForDiscord] = []
    for event in await site_events(session, competitions, now):
        if event.kind == "discord" or event.ends_at is None or event.ends_at <= now:
            continue
        path, cover = banners.get((event.kind, event.id), (None, None))
        events.append(
            SiteEventForDiscord(
                kind=event.kind,
                event_id=int(event.id),
                name=event.title[:NAME_MAX].strip(),
                description=(event.text or "").replace("\r\n", "\n")[:TEXT_MAX].strip(),
                starts_at=event.starts_at,
                ends_at=event.ends_at,
                location=f"{SITE_URL}{event.path}",
                banner_path=path,
                cover_url=cover,
            )
        )
    return SiteEventsForDiscord(site_url=SITE_URL, events=events)


@router.post("/covers", status_code=204)
async def record_cover(
    body: CoverReport, session: AsyncSession = Depends(get_session)
) -> Response:
    """Remember the cover Discord made of a banner, so the bot sets it once."""
    banner = await session.get(CalendarBanner, (body.kind, body.event_id))
    asset = await session.get(Asset, banner.asset_id) if banner else None
    if banner and asset and body.banner_path == f"/assets/file/{asset.filename}":
        banner.discord_image_url = body.image_url
        await session.commit()
    return Response(status_code=204)

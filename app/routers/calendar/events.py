"""The public list of all events."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import Asset, CalendarBanner, DiscordEvent
from app.dependencies import get_session, get_valkey
from app.routers.clan.competitions import list_competitions

from ._bot import SITE_URL
from ._events_cache import read_events, read_version, save_events
from ._site_events import site_events
from .schemas import CalendarEvent, CalendarEvents

router = APIRouter()

_PAST = timedelta(days=365)


def _discord_entry(event: DiscordEvent) -> CalendarEvent:
    return CalendarEvent(
        kind="discord",
        id=str(event.id),
        title=event.name,
        starts_at=event.starts_at,
        ends_at=event.ends_at,
        text=event.description or None,
        discord_url=event.url,
        where=event.channel_name or event.location,
        channel_id=str(event.channel_id) if event.channel_id else None,
        host=event.site_host_name or event.host_name,
        interested=event.interested,
        interested_names=event.interested_names,
        banner_url=event.image_url,
    )


def merge_events(
    site: list[CalendarEvent], discord: list[DiscordEvent]
) -> list[CalendarEvent]:
    """Both lists by start. All Discord events at the address of a site event join it."""
    newest_first = sorted(discord, key=lambda event: event.id, reverse=True)
    oldest = {event.location: event for event in newest_first if event.location}
    merged: list[CalendarEvent] = []
    joined: set[str] = set()
    for event in site:
        page = f"{SITE_URL}{event.path}"
        twin = oldest.get(page)
        if twin is None:
            merged.append(event)
            continue
        joined.add(page)
        update = {
            "discord_url": twin.url,
            "interested": twin.interested,
            "interested_names": twin.interested_names,
        }
        merged.append(event.model_copy(update=update))
    alone = [_discord_entry(event) for event in discord if event.location not in joined]
    return sorted([*merged, *alone], key=lambda event: event.starts_at)


async def _with_banners(
    session: AsyncSession, events: list[CalendarEvent]
) -> list[CalendarEvent]:
    rows = await session.execute(
        select(CalendarBanner.kind, CalendarBanner.event_id, Asset.filename).join(
            Asset, Asset.id == CalendarBanner.asset_id
        )
    )
    files = {(kind, str(event_id)): name for kind, event_id, name in rows.tuples()}
    return [
        event.model_copy(update={"banner_url": f"/assets/file/{name}"})
        if (name := files.get((event.kind, event.id)))
        else event
        for event in events
    ]


@router.get("/events")
async def list_events(
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> CalendarEvents:
    """All events that started in the past year and all planned ones, by start."""
    version = await read_version(valkey)
    if cached := await read_events(valkey, version):
        return cached
    now = datetime.now(UTC)
    competitions = await list_competitions(background_tasks, valkey)
    discord = await session.scalars(
        select(DiscordEvent).where(DiscordEvent.starts_at > now - _PAST)
    )
    site = await _with_banners(session, await site_events(session, competitions, now))
    recent = [event for event in site if event.starts_at > now - _PAST]
    found = CalendarEvents(
        events=merge_events(recent, list(discord)), has_competitions=bool(competitions)
    )
    if found.has_competitions:
        await save_events(valkey, version, found)
    return found

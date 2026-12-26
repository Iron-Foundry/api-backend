"""The site's own events: competitions, PVM Frenzy and Tile Race."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Config,
    FrenzyEvent,
    FrenzySignup,
    FrenzyTemplate,
    TileRaceEvent,
)
from app.routers.clan._constants import _COMP_METRIC_MAP_KEY, _GLOBAL_GUILD_ID
from app.routers.frenzy._standings import ranked_teams

from .schemas import CalendarEvent, CalendarTeam, TileRaceBoard


async def _metric_map(session: AsyncSession) -> dict[str, list[str]]:
    row = await session.execute(
        select(Config.value).where(
            Config.guild_id == _GLOBAL_GUILD_ID, Config.key == _COMP_METRIC_MAP_KEY
        )
    )
    return row.scalar_one_or_none() or {}


def _is_public(model: type[FrenzyEvent | TileRaceEvent], now: datetime) -> Any:
    """An event shows from its sign-ups on and stays after its end, never as a draft."""
    return and_(
        model.starts_at.is_not(None),
        model.ends_at.is_not(None),
        or_(model.is_active, model.signups_open, model.ends_at < now),
    )


async def _frenzy_teams(
    session: AsyncSession, event: FrenzyEvent, now: datetime
) -> list[CalendarTeam]:
    template = await session.get(FrenzyTemplate, event.template_id)
    if template is None or event.starts_at is None or event.starts_at > now:
        return []
    return [
        CalendarTeam(
            name=team["name"], points=team["total_points"], icon_url=team["icon_url"]
        )
        for team in await ranked_teams(session, event, template)
    ]


async def _frenzies(
    session: AsyncSession, metrics: dict[int, list[str]], now: datetime
) -> list[CalendarEvent]:
    counts = (
        select(FrenzySignup.event_id, func.count().label("players"))
        .group_by(FrenzySignup.event_id)
        .subquery()
    )
    rows = await session.execute(
        select(FrenzyEvent, counts.c.players)
        .join(counts, counts.c.event_id == FrenzyEvent.id, isouter=True)
        .where(_is_public(FrenzyEvent, now))
    )
    return [
        CalendarEvent(
            kind="frenzy",
            id=str(event.id),
            title=event.name,
            starts_at=event.starts_at,
            ends_at=event.ends_at,
            text=event.rules,
            path=f"/activities/frenzy?event={event.id}",
            metrics=metrics.get(event.wom_comp_id or 0, []),
            players=players,
            teams=await _frenzy_teams(session, event, now),
        )
        for event, players in rows.tuples().all()
        if event.starts_at is not None
    ]


async def _frenzy_competitions(session: AsyncSession) -> set[int | None]:
    """The competitions that only count points for a PVM Frenzy."""
    return set(await session.scalars(select(FrenzyEvent.wom_comp_id)))


async def _tile_races(session: AsyncSession, now: datetime) -> list[CalendarEvent]:
    rows = await session.scalars(
        select(TileRaceEvent).where(_is_public(TileRaceEvent, now))
    )
    return [
        CalendarEvent(
            kind="tilerace",
            id=str(event.id),
            title=event.name,
            starts_at=event.starts_at,
            ends_at=event.ends_at,
            path=f"/activities/tilerace?event={event.id}",
            board=TileRaceBoard.model_validate(event, from_attributes=True),
        )
        for event in rows
        if event.starts_at is not None
    ]


async def site_events(
    session: AsyncSession, competitions: list[dict[str, Any]], now: datetime
) -> list[CalendarEvent]:
    """All site events that members can see. `competitions` is the Wise Old Man list."""
    configured = await _metric_map(session)
    metrics = {
        comp["id"]: configured.get(str(comp["id"])) or [comp["metric"]]
        for comp in competitions
    }
    hidden = await _frenzy_competitions(session)
    shown = [
        CalendarEvent(
            kind="competition",
            id=str(comp["id"]),
            title=comp["title"],
            starts_at=comp["startsAt"],
            ends_at=comp["endsAt"],
            path=f"/competitions/{comp['id']}",
            metrics=metrics[comp["id"]],
        )
        for comp in competitions
        if comp["id"] not in hidden
    ]
    return [
        *shown,
        *await _frenzies(session, metrics, now),
        *await _tile_races(session, now),
    ]

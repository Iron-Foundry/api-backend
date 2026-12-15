"""Frenzy game chat lines through OSRSClans, and the clan lines that follow a score change.

`broadcast_progress` compares the teams with the marks the event stored at its
last call, then stores the new marks. An event with no stored marks, one from
before the marks existed, stores them and sends nothing.
"""

from __future__ import annotations

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzyTeam, FrenzyTemplate
from app.services.osrsclans.clan_broadcast import broadcast_line
from app.services.osrsclans.client import OsrsClansError

from ._progress_lines import progress_lines
from ._progress_marks import EventMarks, event_marks


async def send_game_line(message: str, account_hash: str | None = None) -> None:
    """Show one line in game, to one member or the whole clan. A refusal is logged."""
    try:
        await broadcast_line(message, account_hash)
    except OsrsClansError as exc:
        # The change is stored and counted. A lost game line must not undo it.
        logger.warning("Frenzy game line did not go out: {}", exc)


async def _locked_event(session: AsyncSession, event_id: int) -> FrenzyEvent | None:
    query = (
        select(FrenzyEvent)
        .where(FrenzyEvent.id == event_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return (await session.scalars(query)).first()


async def _current_marks(session: AsyncSession, event: FrenzyEvent) -> EventMarks:
    template = await session.get(FrenzyTemplate, event.template_id)
    if template is None:
        return {}
    teams = await session.scalars(
        select(FrenzyTeam)
        .where(FrenzyTeam.event_id == event.id)
        .order_by(FrenzyTeam.sort_order, FrenzyTeam.id)
        .execution_options(populate_existing=True)
    )
    return event_marks(template, teams)


async def broadcast_progress(session: AsyncSession, event_id: int) -> None:
    """Tell the clan which teams finished a multiplier or a Frenzy card, or climbed.

    Call it after the change to a team's points is committed.
    """
    event = await _locked_event(session, event_id)
    if event is None:
        return
    current = await _current_marks(session, event)
    previous = event.announced_progress
    event.announced_progress = current
    await session.commit()
    if previous is None:
        return
    for line in progress_lines(previous, current):
        await send_game_line(line)

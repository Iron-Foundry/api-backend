"""Service-key routes for discord-server: its id reports and its start-up resync."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyDiscordEvent, FrenzyEvent
from app.dependencies import get_session, get_valkey, verify_metrics_key

from ._discord_payload import build_command
from ._discord_result import record_result
from ._discord_standings import publish_standings, standings_command
from .discord_schemas import FrenzyDiscordResult, FrenzyStandingsReport
from .discord_setup import event_or_404

router = APIRouter()

_KEY = Depends(verify_metrics_key)


@router.get("/discord/commands")
async def list_resync_commands(
    session: AsyncSession = Depends(get_session), _key: None = _KEY
) -> list[dict[str, Any]]:
    """A sync and a standings command for each event that has Discord channels.

    The bot runs them when it starts. The shapes are the `command` and
    `standings_command` of `fixtures/frenzy_discord.json`.
    """
    rows = await session.execute(
        select(FrenzyEvent, FrenzyDiscordEvent)
        .join(FrenzyDiscordEvent, FrenzyDiscordEvent.event_id == FrenzyEvent.id)
        .where(FrenzyDiscordEvent.category_id.is_not(None))
        .order_by(FrenzyEvent.id)
    )
    commands: list[dict[str, Any]] = []
    for event, info in rows.tuples():
        commands.append(await build_command(session, event, "sync"))
        if info.standings_channel_id is not None:
            commands.append(await standings_command(session, event, info))
    return commands


@router.post("/events/{event_id}/discord/result", status_code=204)
async def record_discord_result(
    event_id: int,
    body: FrenzyDiscordResult,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _key: None = _KEY,
) -> Response:
    """Store the ids of a setup, sync or teardown.

    The first report with a standings channel asks the bot to post the card.
    """
    await event_or_404(session, event_id)
    await record_result(session, event_id, body)
    await session.commit()
    info = await session.get(FrenzyDiscordEvent, event_id)
    if info is not None and info.standings_message_id is None:
        await publish_standings(session, valkey, event_id)
    return Response(status_code=204)


@router.post("/events/{event_id}/discord/standings", status_code=204)
async def record_standings_message(
    event_id: int,
    body: FrenzyStandingsReport,
    session: AsyncSession = Depends(get_session),
    _key: None = _KEY,
) -> Response:
    """Store the id of the standings message, so the next redraw edits it."""
    await event_or_404(session, event_id)
    info = await session.get(FrenzyDiscordEvent, event_id)
    if info is not None:
        info.standings_message_id = body.standings_message_id
        info.updated_at = datetime.now(UTC)
        await session.commit()
    return Response(status_code=204)

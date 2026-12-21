"""The public player cards of the running frenzy event."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzyTemplate
from app.dependencies import get_session, get_valkey
from app.services.frenzy_player_cards.store import read_models, read_prices, read_stats

from ._event_players import event_players
from ._player_drops import player_drops
from .player_card_schemas import (
    PlayerCardModelsOut,
    PlayerCardOut,
    PlayerCardsOut,
    PlayerCardTeamOut,
    PlayerDropOut,
    PlayerSourceOut,
    PlayerStatsOut,
)

router = APIRouter()


@router.get("/active/players", response_model=PlayerCardsOut)
async def get_active_player_cards(
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
) -> PlayerCardsOut:
    """Each player with points: their sources, drops, WOM stats and the 3D models."""
    event = (
        await session.execute(
            select(FrenzyEvent).where(FrenzyEvent.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(404, "No active frenzy event.")
    template = await session.get(FrenzyTemplate, event.template_id)
    if template is None:
        raise HTTPException(404, "The active event has no template.")
    players = await event_players(session, event, template)
    held = await read_stats(valkey, event.id) or {}
    stats = held.get("players", {})
    models = await read_models(valkey, event.id)
    prices = await read_prices(valkey, event.id) or {}
    tiers = template.tiers or {}
    teams = {p.team.slug: p.team for p in players}
    return PlayerCardsOut(
        event_name=event.name,
        teams=[
            PlayerCardTeamOut(slug=t.slug, name=t.name, icon_url=t.icon_url)
            for t in sorted(teams.values(), key=lambda t: (t.sort_order, t.id))
        ],
        players=[
            PlayerCardOut(
                rsn=p.rsn,
                team_slug=p.team.slug,
                clan_rank=p.clan_rank,
                total=p.total,
                sources=[PlayerSourceOut.model_validate(s) for s in p.sources],
                drops=[
                    PlayerDropOut.model_validate(d)
                    for d in player_drops(tiers, p.items, prices)
                ],
                stats=PlayerStatsOut.model_validate(stats[p.rsn])
                if p.rsn in stats
                else None,
            )
            for p in players
        ],
        models=PlayerCardModelsOut.model_validate(models) if models else None,
        stats_built_at=held.get("built_at"),
    )

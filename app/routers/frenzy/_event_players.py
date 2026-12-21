"""All players of one frenzy event: their team, clan rank, sources by kind and point gains.

Three queries for the whole event: its teams, its approved submissions and the clan ranks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam, FrenzyTemplate

from ._draft_standing import clan_ranks
from ._player_drops import ItemKey
from ._player_points import obtained_order, player_steps
from ._player_sources import Source, player_sources
from ._wom_shares import tracked_names


@dataclass
class EventPlayer:
    """One player of the event.

    `gains` are the submission points with their drop times. `drops` counts the
    player's approved drops of each card, and `items` holds each item they dropped.
    """

    rsn: str
    team: FrenzyTeam
    clan_rank: str | None
    sources: list[Source]
    gains: list[tuple[datetime, float]] = field(default_factory=list)
    drops: dict[str, int] = field(default_factory=dict)
    items: set[ItemKey] = field(default_factory=set)

    @property
    def total(self) -> float:
        return sum(pts for s in self.sources for pts in s["parts"].values())

    def cards(self) -> list[Source]:
        """The player's boss cards, the most points first."""
        cards = [s for s in self.sources if s["group"] == "card"]
        return sorted(cards, key=lambda s: -sum(s["parts"].values()))


def _team_players(
    template: FrenzyTemplate, team: FrenzyTeam, subs: list[FrenzySubmission]
) -> dict[str, EventPlayer]:
    wom: dict[str, Any] = team.wom_progress or {}
    players = {
        rsn: EventPlayer(rsn, team, None, sources)
        for rsn, sources in player_sources(template, subs, wom).items()
    }
    steps = player_steps(template, subs, tracked_names(wom))
    for sub, step in zip(obtained_order(subs), steps, strict=True):
        for rsn, pts in step.items():
            if rsn in players:
                players[rsn].gains.append((sub.submitted_at, pts))
        if sub.submission_type == "item" and sub.player_rsn in players:
            player, payload = players[sub.player_rsn], sub.payload or {}
            card = payload.get("source_name", "")
            player.drops[card] = player.drops.get(card, 0) + payload.get("quantity", 1)
            player.items.add(
                (payload.get("tier", ""), card, payload.get("item_name", ""))
            )
    return players


async def event_players(
    session: AsyncSession, event: FrenzyEvent, template: FrenzyTemplate
) -> list[EventPlayer]:
    """The event's players with points, the most points first."""
    teams = (
        (
            await session.execute(
                select(FrenzyTeam)
                .where(FrenzyTeam.event_id == event.id)
                .order_by(FrenzyTeam.sort_order, FrenzyTeam.id)
            )
        )
        .scalars()
        .all()
    )
    subs = (
        (
            await session.execute(
                select(FrenzySubmission).where(
                    FrenzySubmission.event_id == event.id,
                    FrenzySubmission.status == "approved",
                )
            )
        )
        .scalars()
        .all()
    )
    players: list[EventPlayer] = []
    for team in teams:
        own = [s for s in subs if s.team_id == team.id]
        players += _team_players(template, team, own).values()
    ranks = await clan_ranks(session, [p.rsn for p in players])
    for player in players:
        player.clan_rank = ranks.get(player.rsn.lower())
    return sorted(players, key=lambda p: -p.total)

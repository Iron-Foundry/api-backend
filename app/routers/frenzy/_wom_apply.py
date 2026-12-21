"""Store each team's Wise Old Man progress, and each roster player's own, from one
competition details answer."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzyTeam, FrenzyTemplate

from ._progress import _recompute_team_progress
from ._wom_gains import player_metric_gains, team_metric_gains, wom_progress
from ._wom_metrics import tracked_entries
from ._wom_roster import load_roster, roster_key


async def apply_wom_progress(
    session: AsyncSession,
    event: FrenzyEvent,
    template: FrenzyTemplate,
    details: dict[str, Any],
) -> int:
    """Store each team's tracked progress from `details`; returns the teams updated.

    `wom_progress["players"]` keeps each roster player's own progress, which
    splits the team's Wise Old Man points between its players.
    """
    roster: dict[int, set[str]] = {}
    rsn_of_key: dict[str, str] = {}
    team_rsns: dict[int, list[str]] = {}
    for signup, team in await load_roster(session, event.id):
        roster.setdefault(team.id, set()).add(roster_key(signup))
        rsn_of_key[roster_key(signup)] = signup.rsn
        team_rsns.setdefault(team.id, []).append(signup.rsn)
    tracked = tracked_entries(template)
    gains = team_metric_gains(details, roster)
    player_gains = player_metric_gains(details, rsn_of_key)
    teams = await session.execute(
        select(FrenzyTeam).where(FrenzyTeam.event_id == event.id)
    )
    count = 0
    for team in teams.scalars():
        players = {
            rsn: wom_progress(tracked, player_gains.get(rsn, {}))
            for rsn in team_rsns.get(team.id, [])
        }
        team.wom_progress = {
            **wom_progress(tracked, gains.get(team.id, {})),
            "players": players,
        }
        await _recompute_team_progress(session, team)
        count += 1
    return count

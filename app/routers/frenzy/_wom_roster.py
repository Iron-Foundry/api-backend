"""Our frenzy teams as WOM sees them: each signup linked to its WOM player id.

A linked signup follows its WOM player through a name change, so its gains and its
place in the team list carry on under the new name.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzySignup, FrenzyTeam

RosterPair = tuple[FrenzySignup, FrenzyTeam]


async def load_roster(session: AsyncSession, event_id: int) -> list[RosterPair]:
    """Each signup on a team, with its team."""
    rows = await session.execute(
        select(FrenzySignup, FrenzyTeam)
        .join(FrenzyTeam, FrenzyTeam.id == FrenzySignup.team_id)
        .where(FrenzySignup.event_id == event_id)
        .order_by(FrenzyTeam.sort_order, FrenzySignup.id)
    )
    return list(rows.tuples())


def _player(participation: Mapping[str, Any]) -> Mapping[str, Any]:
    return participation.get("player") or {}


def wom_usernames(details: Mapping[str, Any]) -> dict[int, str]:
    """Each participant's current WOM username, by WOM player id."""
    return {
        int(p["id"]): str(p.get("username") or p.get("displayName") or "")
        for p in map(_player, details.get("participations", []))
        if isinstance(p.get("id"), int)
    }


def link_players(signups: Iterable[FrenzySignup], details: Mapping[str, Any]) -> None:
    """Store the WOM player id of each unlinked signup whose RSN a participant carries."""
    by_name: dict[str, int] = {}
    for p in map(_player, details.get("participations", [])):
        if isinstance(p.get("id"), int):
            for name in (p.get("username"), p.get("displayName")):
                if name:
                    by_name[str(name).lower()] = int(p["id"])
    for signup in signups:
        if signup.wom_player_id is None:
            signup.wom_player_id = by_name.get(signup.rsn.lower())


def roster_key(signup: FrenzySignup) -> str:
    """The key a signup's gains match on: its WOM player id once linked, else its RSN."""
    if signup.wom_player_id is not None:
        return f"id:{signup.wom_player_id}"
    return f"name:{signup.rsn.lower()}"


def desired_teams(
    pairs: Sequence[RosterPair], usernames: Mapping[int, str]
) -> list[dict[str, Any]]:
    """Our teams for WOM, each player under their current WOM name once linked.

    A team with no players is left out, because WOM refuses an empty team.
    """
    teams: dict[str, list[str]] = {}
    for signup, team in pairs:
        linked = usernames.get(signup.wom_player_id or -1)
        teams.setdefault(team.name, []).append(linked or signup.rsn)
    return [{"name": n, "participants": p} for n, p in teams.items() if p]


def teams_match(
    desired: Sequence[Mapping[str, Any]], details: Mapping[str, Any]
) -> bool:
    """True when WOM already holds exactly these teams and players, case ignored."""
    held: dict[str, set[str]] = {}
    for p in details.get("participations", []):
        name = str(_player(p).get("username") or "").lower()
        held.setdefault(str(p.get("teamName") or "").lower(), set()).add(name)
    wanted = {
        str(t["name"]).lower(): {str(n).lower() for n in t["participants"]}
        for t in desired
    }
    return held == wanted

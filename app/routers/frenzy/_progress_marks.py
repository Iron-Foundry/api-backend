"""Each team's points, finished multipliers and Frenzy cards: the state the clan lines compare."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from app.db.models import FrenzyTeam, FrenzyTemplate

from ._multipliers import is_multiplier_unlocked, item_counts_by_name
from ._scoring import _compute_team_scores, is_frenzy_card

TeamMarks = dict[str, Any]
EventMarks = dict[str, TeamMarks]


def finished_multipliers(
    template: FrenzyTemplate, item_progress: dict[str, Any]
) -> list[str]:
    """The names of the multipliers the team holds one of each required item for.

    A multiplier with no requirement is never finished, because no drop finishes it.
    """
    counts = item_counts_by_name(template.tiers or {}, item_progress)
    return sorted(
        {
            str(m["name"])
            for m in template.multipliers or []
            if m.get("name")
            and m.get("requirement")
            and is_multiplier_unlocked(m, counts)
        }
    )


def frenzy_cards(
    template: FrenzyTemplate, item_progress: dict[str, Any]
) -> list[list[str]]:
    """Each card with Frenzy active, as `[tier, card]`."""
    return sorted(
        [tier, str(source.get("name", ""))]
        for tier, data in (template.tiers or {}).items()
        for source in data.get("sources", [])
        if is_frenzy_card(tier, source, item_progress)
    )


def team_marks(template: FrenzyTemplate, team: FrenzyTeam) -> TeamMarks:
    progress = team.item_progress or {}
    return {
        "name": team.name,
        "points": _compute_team_scores(template, team)["total"],
        "multipliers": finished_multipliers(template, progress),
        "frenzy": frenzy_cards(template, progress),
    }


def event_marks(template: FrenzyTemplate, teams: Iterable[FrenzyTeam]) -> EventMarks:
    """The marks of each team by its id, in board order."""
    return {str(team.id): team_marks(template, team) for team in teams}

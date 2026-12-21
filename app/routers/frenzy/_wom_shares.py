"""Each player's share of the points of the entries Wise Old Man tracks.

`team.wom_progress` holds the team's value per tracked entry and, under
`players`, each roster player's own value. An entry's points split by each
player's own value, the same rule as a submitted activity or milestone.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.db.models import FrenzyTemplate

from ._scoring import _calc_tier_entry_points

KINDS = ("activity", "milestone")


def tracked_names(wom: Mapping[str, Any]) -> frozenset[str]:
    """The activity and milestone names whose value comes from Wise Old Man."""
    return frozenset(name for kind in KINDS for name in (wom.get(kind) or {}))


def _entries(template: FrenzyTemplate, kind: str) -> list[dict[str, Any]]:
    if kind == "activity":
        return list(template.activities or [])
    return [e for group in (template.milestones or {}).values() for e in group]


def wom_entry_shares(
    template: FrenzyTemplate, wom: Mapping[str, Any]
) -> list[tuple[str, str, dict[str, float]]]:
    """Each tracked entry as its kind, its name and each player's points from it."""
    players: Mapping[str, Any] = wom.get("players") or {}
    out: list[tuple[str, str, dict[str, float]]] = []
    for kind in KINDS:
        team_values: Mapping[str, int] = wom.get(kind) or {}
        for entry in _entries(template, kind):
            name = entry.get("name", "")
            if name not in team_values:
                continue
            points = _calc_tier_entry_points(entry, team_values[name])
            weights = {
                rsn: float((own.get(kind) or {}).get(name, 0))
                for rsn, own in players.items()
            }
            total = sum(weights.values())
            shares = {
                rsn: points * weight / total
                for rsn, weight in weights.items()
                if total > 0 and weight > 0
            }
            out.append((kind, name, shares))
    return out


def wom_shares(template: FrenzyTemplate, wom: Mapping[str, Any]) -> dict[str, float]:
    """Each player's points from the tracked entries; they add up to the team's."""
    shares: dict[str, float] = {}
    for _kind, _name, entry in wom_entry_shares(template, wom):
        for rsn, pts in entry.items():
            shares[rsn] = shares.get(rsn, 0.0) + pts
    return shares

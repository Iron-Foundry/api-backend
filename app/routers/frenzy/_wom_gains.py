"""Team gains from one Wise Old Man competition details answer, by roster RSN."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ._wom_metrics import TrackedKey

Roster = Mapping[int, set[str]]


def _keys(participation: Mapping[str, Any]) -> list[str]:
    """The roster keys a participant can match: its player id, then its names."""
    player = participation.get("player") or {}
    keys = [f"id:{player['id']}"] if isinstance(player.get("id"), int) else []
    names = (player.get("username"), player.get("displayName"))
    return keys + [f"name:{str(n).lower()}" for n in names if n]


def _gained(delta: Mapping[str, Any]) -> int:
    value = (delta.get("values") or {}).get("gained", 0)
    return max(0, int(value)) if isinstance(value, (int, float)) else 0


def team_metric_gains(
    details: Mapping[str, Any], roster: Roster
) -> dict[int, dict[str, int]]:
    """Each team's summed gain per metric, from the participants on its roster.

    `roster` holds `roster_key` values: `id:<wom player id>` or `name:<lowercase rsn>`.
    A participant on no team is skipped.
    """
    team_of = {key: team for team, keys in roster.items() for key in keys}
    gains: dict[int, dict[str, int]] = {team: {} for team in roster}
    for participation in details.get("participations", []):
        team = next((team_of[k] for k in _keys(participation) if k in team_of), None)
        if team is None:
            continue
        for delta in participation.get("deltas", []):
            metric = delta.get("metric")
            if isinstance(metric, str) and metric != "total":
                gains[team][metric] = gains[team].get(metric, 0) + _gained(delta)
    return gains


def player_metric_gains(
    details: Mapping[str, Any], rsn_of_key: Mapping[str, str]
) -> dict[str, dict[str, int]]:
    """Each roster player's gain per metric, keyed by their signup RSN.

    `rsn_of_key` maps each `roster_key` to the signup's RSN. A participant on no
    team is skipped.
    """
    gains: dict[str, dict[str, int]] = {}
    for participation in details.get("participations", []):
        rsn = next(
            (rsn_of_key[k] for k in _keys(participation) if k in rsn_of_key), None
        )
        if rsn is None:
            continue
        mine = gains.setdefault(rsn, {})
        for delta in participation.get("deltas", []):
            metric = delta.get("metric")
            if isinstance(metric, str) and metric != "total":
                mine[metric] = mine.get(metric, 0) + _gained(delta)
    return gains


def wom_progress(
    tracked: Mapping[TrackedKey, tuple[str, ...]], gains: Mapping[str, int]
) -> dict[str, dict[str, int]]:
    """A team's tracked progress, `{"activity": {...}, "milestone": {...}}`.

    A grouped entry counts the sum of its metrics. An unseen metric counts 0.
    """
    out: dict[str, dict[str, int]] = {"activity": {}, "milestone": {}}
    for (kind, name), metrics in tracked.items():
        out[kind][name] = sum(gains.get(m, 0) for m in metrics)
    return out

"""When each goal started. The server records it, and a member's save never sets it."""

from __future__ import annotations

from datetime import date
from typing import Any

type SavedGoal = dict[str, Any]

_SERVER_FIELDS = ("started_on", "carried_from")


def with_starts(
    goals: list[SavedGoal], stored: list[SavedGoal], today: date
) -> list[SavedGoal]:
    """The goals to save, a new one with `today` and a stored one with its own start.

    A stored goal from before starts were recorded has none, and it stays without.
    """
    starts = {
        goal["id"]: {name: goal[name] for name in _SERVER_FIELDS if goal.get(name)}
        for goal in stored
        if "id" in goal
    }
    new = {"started_on": today.isoformat()}
    return [_member_part(goal) | starts.get(goal["id"], new) for goal in goals]


def _member_part(goal: SavedGoal) -> SavedGoal:
    return {name: value for name, value in goal.items() if name not in _SERVER_FIELDS}

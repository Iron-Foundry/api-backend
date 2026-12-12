"""A competition participant's progress from WOM's `deltas`, which replace `progress` and `levels`.

WOM ranks a competition by one delta: the `"total"` entry when it has several metrics,
else its only entry. The deprecated `progress` and `levels` mirror that same entry.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

TOTAL = "total"


def ranking_delta(participation: Mapping[str, Any]) -> Mapping[str, Any]:
    """The delta WOM ranks the participant by; empty when the answer carries none."""
    deltas = [d for d in participation.get("deltas") or [] if isinstance(d, Mapping)]
    total = next((d for d in deltas if d.get("metric") == TOTAL), None)
    if total is not None:
        return total
    return deltas[0] if deltas else {}


def ranked_values(participation: Mapping[str, Any]) -> dict[str, Any]:
    """The participant's `start`, `end` and `gained` in the ranking metric."""
    return dict(ranking_delta(participation).get("values") or {})


def ranked_levels(participation: Mapping[str, Any]) -> dict[str, Any]:
    """The participant's level `start`, `end` and `gained` in the ranking metric."""
    return dict(ranking_delta(participation).get("levels") or {})


def ranked_gained(participation: Mapping[str, Any]) -> int | float:
    """The participant's gain in the ranking metric, 0 when WOM gives none."""
    gained = ranked_values(participation).get("gained", 0)
    return gained if isinstance(gained, (int, float)) else 0

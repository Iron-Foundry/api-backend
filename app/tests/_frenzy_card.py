"""One frenzy card for the tests: a tier with two sources, an activity, a milestone."""

from __future__ import annotations

from typing import Any

TIERS: dict[str, Any] = {
    "Tier 1": {
        "order": 0,
        "sources": [
            {"name": "Vorkath", "items": [{"name": "Vorkath's head"}]},
            {"name": "Zulrah", "items": [{"name": "Tanzanite fang"}]},
        ],
    }
}
ACTIVITIES: list[Any] = [
    {"name": "Wintertodt", "point_step": 5, "tier1": 10, "tier2": 20, "tier3": 30}
]
MILESTONES: dict[str, Any] = {
    "Skilling": [{"name": "Total level", "point_step": 5, "tier1": 1500}]
}

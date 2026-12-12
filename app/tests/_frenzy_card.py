"""One frenzy card for the tests: a tier of three sources, two activities, a milestone.

Dragon pickaxe sits on two sources, so a drop of it from elsewhere is not sure.
Wise Old Man tracks Wintertodt, and it tracks neither Barbarian Assault nor
Total level.
"""

from __future__ import annotations

from typing import Any

TIERS: dict[str, Any] = {
    "Tier 1": {
        "order": 0,
        "sources": [
            {"name": "Vorkath", "items": [{"name": "Vorkath's head"}]},
            {
                "name": "Zulrah",
                "items": [{"name": "Tanzanite fang"}, {"name": "Dragon pickaxe"}],
            },
            {"name": "Kalphite Queen", "items": [{"name": "Dragon pickaxe"}]},
        ],
    }
}
ACTIVITIES: list[Any] = [
    {"name": "Wintertodt", "tier1": 10, "tier1_points": 5},
    {
        "name": "Barbarian Assault",
        "tier1": 10,
        "tier2": 20,
        "tier3": 30,
        "tier1_points": 5,
        "tier2_points": 5,
        "tier3_points": 5,
    },
]
MILESTONES: dict[str, Any] = {
    "Skilling": [{"name": "Total level", "tier1": 1500, "tier1_points": 5}]
}

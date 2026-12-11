from __future__ import annotations

from typing import Any

import pytest

from app.routers.frenzy._clansocket_match import CardMatch, card_match

TIERS: dict[str, Any] = {
    "Tier 2": {
        "order": 1,
        "sources": [
            {
                "name": "Dragons",
                "items": [
                    {"name": "Draconic visage", "rate_source": "Vorkath#Post-quest"},
                    {"name": "Dragon bones", "rate_source": None},
                ],
            },
        ],
    },
    "Tier 1": {
        "order": 0,
        "sources": [
            {"name": "Zulrah", "items": [{"name": "Tanzanite fang"}]},
            {"name": "Vorkath", "items": [{"name": "Vorkath's head"}]},
            {"name": "Barrows", "items": [{"name": "Dragon bones"}]},
            {
                "name": "Wilderness Bosses",
                "game_sources": ["Artio", " Callisto "],
                "items": [{"name": "Dragon pickaxe"}],
            },
            {"name": "Kalphite Queen", "items": [{"name": "Dragon pickaxe"}]},
        ],
    },
}


@pytest.mark.parametrize(
    ("loot_source", "item_name", "expected"),
    [
        ("Vorkath", "vorkath's head", ("Tier 1", "Vorkath", "Vorkath's head", True)),
        ("Vorkath", "Draconic visage", ("Tier 2", "Dragons", "Draconic visage", True)),
        ("Zulrah", "Vorkath's head", ("Tier 1", "Vorkath", "Vorkath's head", True)),
        (None, "Tanzanite fang", ("Tier 1", "Zulrah", "Tanzanite fang", True)),
        ("Barrows", "Dragon bones", ("Tier 1", "Barrows", "Dragon bones", True)),
        ("Vorkath", "Dragon bones", ("Tier 1", "Barrows", "Dragon bones", False)),
        (
            "artio",
            "Dragon pickaxe",
            ("Tier 1", "Wilderness Bosses", "Dragon pickaxe", True),
        ),
        (
            "Callisto",
            "Dragon pickaxe",
            ("Tier 1", "Wilderness Bosses", "Dragon pickaxe", True),
        ),
        (
            "Kalphite Queen",
            "Dragon pickaxe",
            ("Tier 1", "Kalphite Queen", "Dragon pickaxe", True),
        ),
        (
            "Venenatis",
            "Dragon pickaxe",
            ("Tier 1", "Wilderness Bosses", "Dragon pickaxe", False),
        ),
        ("Vorkath", "Wrath rune", None),
    ],
)
def test_drop_matches_card_item(
    loot_source: str | None, item_name: str, expected: tuple[Any, ...] | None
) -> None:
    found = card_match(TIERS, loot_source, item_name)
    assert found == (CardMatch(*expected) if expected else None)

"""Live OSRSClans loot rate and drop source shapes for the tests.

Each shape copies a live answer from https://osrsclans.cc/api/v1/loot-rates
(2026-12-09). The OSRSClans client refuses an answer that lacks a field, so a
test changes a row through these builders, never by hand.
"""

from __future__ import annotations

from typing import Any

_LOOT_SOURCE: dict[str, Any] = {
    "source": "Vorkath#Post-quest",
    "page": "Vorkath",
    "section": "Post-quest",
    "category": "boss",
    "dropTypes": ["combat"],
    "rows": 84,
    "pricedRows": 77,
    "gpPerHour": 4872803.876840965,
    "killsPerHour": 34.0,
    "killsPerHourIronman": 34.0,
    "killRateSource": "wom",
    "womMetric": "vorkath",
    "collectionLogPage": "Vorkath",
    "collectionLogRows": 6,
    "drops": [],
}

_LOOT_LINE: dict[str, Any] = {
    "rarity": "1/50",
    "altRarity": None,
    "rolls": 1.0,
    "quantity": "1",
    "quantityLow": 1.0,
    "quantityHigh": 1.0,
    "noted": False,
    "approximate": False,
    "group": "Tertiary",
}

_LOOT_RATE: dict[str, Any] = {
    "itemId": 21907,
    "itemName": "Vorkath's head",
    "source": "Vorkath#Post-quest",
    "page": "Vorkath",
    "section": "Post-quest",
    "category": "boss",
    "dropType": "combat",
    "group": "Tertiary",
    "lines": [_LOOT_LINE],
    "chance": 0.020000000000000018,
    "altChance": None,
    "perPurple": False,
    "uniquesPerRaid": None,
    "chancePerRaid": None,
    "killsPerHour": 34.0,
    "killsPerHourIronman": 34.0,
    "killRateSource": "wom",
    "womMetric": "vorkath",
    "skill": None,
    "dropsPerHour": 0.6800000000000006,
    "meanQuantity": 1.0,
    "gpPerHour": None,
    "gePrice": None,
    "highAlchemy": 30000,
    "collectionLog": True,
    "collectionLogPage": "Vorkath",
    "readAt": "2026-11-25T04:33:22.443951Z",
}


def loot_source(**fields: Any) -> dict[str, Any]:
    return {**_LOOT_SOURCE, **fields}


def loot_line(**fields: Any) -> dict[str, Any]:
    return {**_LOOT_LINE, **fields}


def loot_rate(**fields: Any) -> dict[str, Any]:
    return {**_LOOT_RATE, **fields}

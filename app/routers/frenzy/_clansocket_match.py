from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class CardMatch:
    """The tier, card and item a drop counts for, and if its source agrees."""

    tier: str
    source_name: str
    item_name: str
    source_checked: bool


def rate_source_name(rate_source: str | None) -> str | None:
    """The source name of an OSRSClans source key, such as `Vorkath#Post-quest`."""
    if not rate_source:
        return None
    return rate_source.split("#", 1)[0]


def _tiers_in_board_order(tiers: Mapping[str, Any]) -> list[str]:
    return sorted(tiers, key=lambda name: tiers[name].get("order", 0))


def _is_same_name(left: str | None, right: str | None) -> bool:
    return (
        left is not None and right is not None and left.casefold() == right.casefold()
    )


def _candidates(tiers: Mapping[str, Any], item_name: str) -> Iterator[CardMatch]:
    for tier in _tiers_in_board_order(tiers):
        for card in tiers[tier].get("sources", []):
            for item in card.get("items", []):
                if _is_same_name(item.get("name"), item_name):
                    yield CardMatch(tier, card["name"], item["name"], False)


def _source_agrees(
    tiers: Mapping[str, Any], match: CardMatch, loot_source: str | None
) -> bool:
    if _is_same_name(match.source_name, loot_source):
        return True
    for card in tiers[match.tier].get("sources", []):
        if card["name"] != match.source_name:
            continue
        for item in card.get("items", []):
            if item["name"] == match.item_name:
                picked = rate_source_name(item.get("rate_source"))
                return _is_same_name(picked, loot_source)
    return False


def card_match(
    tiers: Mapping[str, Any], loot_source: str | None, item_name: str
) -> CardMatch | None:
    """The first source-checked card item, else the first by name, else None."""
    found = list(_candidates(tiers, item_name))
    for match in found:
        if _source_agrees(tiers, match, loot_source):
            return CardMatch(match.tier, match.source_name, match.item_name, True)
    return found[0] if found else None

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from typing import Any


@dataclass(frozen=True, slots=True)
class CardMatch:
    """The tier, card and item a drop counts for, and if the match is sure.

    A match is sure when the drop's source agrees with the card, or when the
    item is on one card only. A sure match is approved where the event trusts
    ClanSocket.
    """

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
        left is not None
        and right is not None
        and left.strip().casefold() == right.strip().casefold()
    )


def _candidates(
    tiers: Mapping[str, Any], item_name: str
) -> Iterator[tuple[CardMatch, Mapping[str, Any], Mapping[str, Any]]]:
    for tier in _tiers_in_board_order(tiers):
        for card in tiers[tier].get("sources", []):
            for item in card.get("items", []):
                if _is_same_name(item.get("name"), item_name):
                    yield CardMatch(tier, card["name"], item["name"], False), card, item


def _source_agrees(
    card: Mapping[str, Any], item: Mapping[str, Any], loot_source: str | None
) -> bool:
    names = [
        card.get("name"),
        *card.get("game_sources", []),
        rate_source_name(item.get("rate_source")),
    ]
    return any(_is_same_name(name, loot_source) for name in names)


def card_match(
    tiers: Mapping[str, Any], loot_source: str | None, item_name: str
) -> CardMatch | None:
    """The first card item whose source agrees, else the item's only card item.

    An item on several cards whose sources all disagree matches its first card
    item, not sure. An item on no card matches nothing.
    """
    found = list(_candidates(tiers, item_name))
    for match, card, item in found:
        if _source_agrees(card, item, loot_source):
            return replace(match, source_checked=True)
    if len(found) == 1:
        return replace(found[0][0], source_checked=True)
    return found[0][0] if found else None

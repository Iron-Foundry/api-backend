"""The drops a player card shows: the player's rarest distinct items from their approved drops.

Each drop takes the card item's own image (`icon_url`), its drop rate (`drop_denom`, one in N)
and its Grand Exchange price from the service's price map. An item with no image cannot draw,
so it is left out. Two sources that drop the same item name show it once, at its rarest.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

DROPS_PER_PLAYER = 12

ItemKey = tuple[str, str, str]


def _card_item(tiers: Mapping[str, Any], key: ItemKey) -> Mapping[str, Any] | None:
    tier_name, source_name, item_name = key
    tier = tiers.get(tier_name)
    if not isinstance(tier, Mapping):
        return None
    source = next(
        (s for s in tier.get("sources", []) if s.get("name") == source_name), None
    )
    if source is None:
        return None
    return next(
        (i for i in source.get("items", []) if i.get("name") == item_name), None
    )


def _rarity(drop: Mapping[str, Any]) -> float:
    return -(drop["drop_denom"] or 0)


def player_drops(
    tiers: Mapping[str, Any],
    keys: Iterable[ItemKey],
    prices: Mapping[str, Mapping[str, int]],
) -> list[dict[str, Any]]:
    """The player's drops, the rarest first, at most DROPS_PER_PLAYER of them."""
    by_name: dict[str, dict[str, Any]] = {}
    for key in keys:
        item = _card_item(tiers, key)
        if item is None or not item.get("icon_url"):
            continue
        drop = {
            "icon_url": item["icon_url"],
            "drop_denom": item.get("drop_denom"),
            "price": prices.get(item.get("rate_source") or "", {}).get(key[2]),
        }
        held = by_name.get(key[2])
        if held is None or _rarity(drop) < _rarity(held):
            by_name[key[2]] = drop
    return sorted(by_name.values(), key=_rarity)[:DROPS_PER_PLAYER]

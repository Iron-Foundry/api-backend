from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def _card_problem(tier: str, card: Mapping[str, Any]) -> str | None:
    seen: set[str] = set()
    for item in card.get("items", []):
        name = str(item.get("name", "")).strip() if isinstance(item, Mapping) else ""
        if not name:
            return f"The card {card.get('name')} in {tier} has an item with no name."
        if name.lower() in seen:
            return f"The card {card.get('name')} in {tier} lists {name} more than once."
        seen.add(name.lower())
    return None


def card_item_problem(tiers: Mapping[str, Any]) -> str | None:
    """The first card that holds an item with no name or one item twice, else None.

    One item on two cards is allowed. Both defects break scoring silently: a blank
    item keeps the card from Frenzy, and a repeated item scores twice.
    """
    for tier, data in tiers.items():
        sources = data.get("sources", []) if isinstance(data, Mapping) else []
        for card in sources:
            if isinstance(card, Mapping) and (problem := _card_problem(tier, card)):
                return problem
    return None

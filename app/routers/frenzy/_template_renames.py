"""Find the cards a template save renames, and move drop keys to the new names.

Drops are keyed by name: a submission payload holds its tier and card names, and
a team's `item_progress` keys are `tier.card.item`.
"""

from __future__ import annotations

from typing import Any

CardRef = tuple[str, str]


def _cards(tiers: dict[str, Any]) -> dict[CardRef, set[str]]:
    return {
        (tier, source.get("name", "")): {
            item.get("name", "") for item in source.get("items", [])
        }
        for tier, data in tiers.items()
        for source in data.get("sources", [])
    }


def _best_match(items: set[str], others: dict[CardRef, set[str]]) -> CardRef | None:
    shared = {ref: len(items & other) for ref, other in others.items()}
    top = max(shared.values(), default=0)
    hits = [ref for ref, count in shared.items() if count == top]
    return hits[0] if top > 0 and len(hits) == 1 else None


def card_renames(old: dict[str, Any], new: dict[str, Any]) -> dict[CardRef, CardRef]:
    """Return each card the save renames, as its old (tier, card) to its new one.

    A card counts as renamed when its old name is gone, the new name is new, and
    the two cards share more items with each other than with any other changed
    card. A tie or no shared item moves nothing.
    """
    old_cards, new_cards = _cards(old), _cards(new)
    gone = {ref: items for ref, items in old_cards.items() if ref not in new_cards}
    added = {ref: items for ref, items in new_cards.items() if ref not in old_cards}
    renames: dict[CardRef, CardRef] = {}
    for ref, items in gone.items():
        target = _best_match(items, added)
        if target is not None and _best_match(added[target], gone) == ref:
            renames[ref] = target
    return renames


def renamed_payload(
    payload: dict[str, Any], renames: dict[CardRef, CardRef]
) -> dict[str, Any] | None:
    """Return the payload under its card's new name, or None when it keeps its name."""
    target = renames.get((payload.get("tier", ""), payload.get("source_name", "")))
    if target is None:
        return None
    return {**payload, "tier": target[0], "source_name": target[1]}


def _renamed_key(key: str, prefixes: list[tuple[str, str]]) -> str:
    for old, new in prefixes:
        if key.startswith(old):
            return new + key[len(old) :]
    return key


def renamed_progress(
    progress: dict[str, Any], renames: dict[CardRef, CardRef]
) -> dict[str, Any]:
    """Return `progress` with each renamed card's keys under its new name.

    Two counts that land on one key add up.
    """
    prefixes = sorted(
        ((f"{t}.{c}.", f"{nt}.{nc}.") for (t, c), (nt, nc) in renames.items()),
        key=lambda pair: len(pair[0]),
        reverse=True,
    )
    result: dict[str, Any] = {}
    for key, count in progress.items():
        new_key = _renamed_key(key, prefixes)
        result[new_key] = result.get(new_key, 0) + count
    return result

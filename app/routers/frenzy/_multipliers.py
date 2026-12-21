"""Which frenzy multipliers a team has unlocked, and the factor each card gets."""

from __future__ import annotations

from typing import Any

from app.db.models import FrenzyTemplate


def item_counts_by_name(
    tiers: dict[str, Any], item_progress: dict[str, Any]
) -> dict[str, int]:
    """How many of each item name a team holds, summed over all cards.

    `item_progress` keys are `tier.source.item`; a multiplier names bare items.
    """
    counts: dict[str, int] = {}
    for tier_name, tier_data in tiers.items():
        for source in tier_data.get("sources", []):
            for item in source.get("items", []):
                name = item.get("name", "")
                key = f"{tier_name}.{source.get('name', '')}.{name}"
                counts[name] = counts.get(name, 0) + int(item_progress.get(key, 0))
    return counts


def is_multiplier_unlocked(mult: dict[str, Any], counts: dict[str, int]) -> bool:
    """True when the team holds one of each item the multiplier requires."""
    return all(counts.get(r, 0) > 0 for r in mult.get("requirement", []))


def unlocked_factors(
    template: FrenzyTemplate, item_progress: dict[str, Any]
) -> dict[str, float]:
    """The product of the unlocked multiplier factors, by the card name they affect."""
    counts = item_counts_by_name(template.tiers or {}, item_progress)
    factors: dict[str, float] = {}
    for m in template.multipliers or []:
        if not is_multiplier_unlocked(m, counts):
            continue
        for src in m.get("affects", []):
            factors[src] = factors.get(src, 1.0) * m.get("factor", 1.0)
    return factors

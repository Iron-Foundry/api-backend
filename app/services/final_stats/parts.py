"""The pure parts of Final Stats: the rarest collection log items and the task tiers."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .schemas import (
    CollectionLogItemOut,
    CombatAchievementsOut,
    CombatAchievementTierOut,
)

TIERS = ("EASY", "MEDIUM", "HARD", "ELITE", "MASTER", "GRANDMASTER")
RAREST_LIMIT = 20


def rarest_items(
    items: Iterable[Mapping[str, Any]],
    one_in: Mapping[int, int],
    shown_names: set[str],
    limit: int = RAREST_LIMIT,
) -> list[CollectionLogItemOut]:
    """The rarest logged items, each once, without the items the image already shows."""
    found: dict[int, CollectionLogItemOut] = {}
    for item in items:
        item_id = int(item["itemId"])
        if str(item["name"]).casefold() in shown_names or item_id in found:
            continue
        found[item_id] = CollectionLogItemOut(
            item_id=item_id, name=str(item["name"]), one_in=one_in.get(item_id)
        )
    ranked = sorted(found.values(), key=lambda item: item.one_in or 0, reverse=True)
    return ranked[:limit]


def combat_achievements(
    tasks: Iterable[tuple[int, str, int]], completed: set[int]
) -> CombatAchievementsOut | None:
    """Done and total per tier, and the points, from the catalog and the done ids."""
    totals: dict[str, int] = dict.fromkeys(TIERS, 0)
    done: dict[str, int] = dict.fromkeys(TIERS, 0)
    points = 0
    for task_id, tier, task_points in tasks:
        if tier not in totals:
            continue
        totals[tier] += 1
        if task_id in completed:
            done[tier] += 1
            points += task_points
    if not any(totals.values()):
        return None
    tiers = [
        CombatAchievementTierOut(tier=tier.title(), done=done[tier], total=totals[tier])
        for tier in TIERS
    ]
    return CombatAchievementsOut(tiers=tiers, points=points)

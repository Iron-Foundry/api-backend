from __future__ import annotations

from typing import Any

from app.db.models import FrenzyTeam, FrenzyTemplate

from ._multipliers import unlocked_factors
from ._points import ordered_tiers, round_half_up


def _calc_item_points(item: dict[str, Any], obtained: int) -> int:
    base_pts: int = round_half_up(item.get("points", 0))
    dup_pts: int = round_half_up(base_pts / 2)
    required: int = item.get("required", 1)
    dup_required: int = item.get("duplicate_required", 1)
    base_copies = min(obtained, required)
    dup_copies = min(max(0, obtained - required), max(0, dup_required))
    return base_copies * base_pts + dup_copies * dup_pts


TIER_KEYS = ("tier1", "tier2", "tier3", "tier4")


def _calc_tier_entry_points(entry: dict[str, Any], current_value: float) -> int:
    """The sum of each reached tier's own points; all four reached apply the multiplier."""
    reached = [t for t in TIER_KEYS if current_value >= entry.get(t, 0)]
    base = sum(entry.get(f"{t}_points", 0) for t in reached)
    if len(reached) == len(TIER_KEYS):
        return round_half_up(base * entry.get("multiplier", 1))
    return round_half_up(base)


FRENZY_FACTOR = 1.25


def _obtained(
    tier_name: str,
    source: dict[str, Any],
    item: dict[str, Any],
    progress: dict[str, Any],
) -> int:
    key = f"{tier_name}.{source.get('name', '')}.{item.get('name', '')}"
    return int(progress.get(key, 0))


def is_frenzy_card(
    tier_name: str, source: dict[str, Any], item_progress: dict[str, Any]
) -> bool:
    """True when each item on the card has one copy, whatever its required count."""
    items = source.get("items", [])
    return bool(items) and all(
        _obtained(tier_name, source, item, item_progress) >= 1 for item in items
    )


def card_points(
    template: FrenzyTemplate, item_progress: dict[str, Any]
) -> dict[tuple[str, str], int]:
    """Each card's points by `(tier, card name)`, its multipliers and frenzy included."""
    factors = unlocked_factors(template, item_progress)
    points: dict[tuple[str, str], int] = {}
    for tier_name, tier_data in ordered_tiers(template.tiers or {}):
        for source in tier_data.get("sources", []):
            src_pts = sum(
                _calc_item_points(
                    item, _obtained(tier_name, source, item, item_progress)
                )
                for item in source.get("items", [])
            )
            factor = factors.get(source.get("name", ""), 1.0)
            if is_frenzy_card(tier_name, source, item_progress):
                factor *= FRENZY_FACTOR
            card = (tier_name, source.get("name", ""))
            points[card] = points.get(card, 0) + round_half_up(src_pts * factor)
    return points


def _tier_points(
    template: FrenzyTemplate, item_progress: dict[str, Any]
) -> dict[str, int]:
    tier_pts = {tier: 0 for tier, _ in ordered_tiers(template.tiers or {})}
    for (tier, _), pts in card_points(template, item_progress).items():
        tier_pts[tier] += pts
    return tier_pts


def _compute_scores_from_progress(
    template: FrenzyTemplate,
    item_progress: dict[str, Any],
    activity_progress: dict[str, Any],
    milestone_progress: dict[str, Any],
) -> dict[str, Any]:
    tier_pts = _tier_points(template, item_progress)

    activity_pts = sum(
        _calc_tier_entry_points(act, activity_progress.get(act.get("name", ""), 0))
        for act in (template.activities or [])
    )

    milestone_pts = sum(
        _calc_tier_entry_points(entry, milestone_progress.get(entry.get("name", ""), 0))
        for entries in (template.milestones or {}).values()
        for entry in entries
    )

    return {
        "tier_points": tier_pts,
        "activity_points": activity_pts,
        "milestone_points": milestone_pts,
        "total": sum(tier_pts.values()) + activity_pts + milestone_pts,
    }


def _compute_team_scores(template: FrenzyTemplate, team: FrenzyTeam) -> dict[str, Any]:
    return _compute_scores_from_progress(
        template,
        team.item_progress or {},
        team.activity_progress or {},
        team.milestone_progress or {},
    )

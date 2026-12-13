from __future__ import annotations

from typing import Any

from app.db.models import FrenzyTeam, FrenzyTemplate

from ._points import ordered_tiers, round_half_up


def _calc_item_points(item: dict[str, Any], obtained: int) -> int:
    base_pts: int = round_half_up(item.get("points", 0))
    dup_pts: int = round_half_up(base_pts / 2)
    required: int = item.get("required", 1)
    dup_required: int = item.get("duplicate_required", 1)
    base_copies = min(obtained, required)
    dup_copies = min(max(0, obtained - required), max(0, dup_required))
    return base_copies * base_pts + dup_copies * dup_pts


_calc_item_pts = _calc_item_points


TIER_KEYS = ("tier1", "tier2", "tier3", "tier4")


def _calc_tier_entry_points(entry: dict[str, Any], current_value: float) -> int:
    """The sum of each reached tier's own points; all four reached apply the multiplier."""
    reached = [t for t in TIER_KEYS if current_value >= entry.get(t, 0)]
    base = sum(entry.get(f"{t}_points", 0) for t in reached)
    if len(reached) == len(TIER_KEYS):
        return round_half_up(base * entry.get("multiplier", 1))
    return round_half_up(base)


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


def _is_multiplier_unlocked(mult: dict[str, Any], counts: dict[str, int]) -> bool:
    return all(counts.get(r, 0) > 0 for r in mult.get("requirement", []))


def _unlocked_factors(
    template: FrenzyTemplate, item_progress: dict[str, Any]
) -> dict[str, float]:
    counts = item_counts_by_name(template.tiers or {}, item_progress)
    factors: dict[str, float] = {}
    for m in template.multipliers or []:
        if not _is_multiplier_unlocked(m, counts):
            continue
        for src in m.get("affects", []):
            factors[src] = factors.get(src, 1.0) * m.get("factor", 1.0)
    return factors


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


def _tier_points(
    template: FrenzyTemplate, item_progress: dict[str, Any]
) -> dict[str, int]:
    factors = _unlocked_factors(template, item_progress)
    tier_pts: dict[str, int] = {}
    for tier_name, tier_data in ordered_tiers(template.tiers or {}):
        t_pts = 0
        for source in tier_data.get("sources", []):
            src_pts = sum(
                _calc_item_pts(item, _obtained(tier_name, source, item, item_progress))
                for item in source.get("items", [])
            )
            factor = factors.get(source.get("name", ""), 1.0)
            if is_frenzy_card(tier_name, source, item_progress):
                factor *= FRENZY_FACTOR
            t_pts += round_half_up(src_pts * factor)
        tier_pts[tier_name] = t_pts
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

"""The Wise Old Man metric of a frenzy activity or milestone, found by its name."""

from __future__ import annotations

from app.db.models import FrenzyTemplate

from ._constants import _ACTIVITY_METRICS, _BOSS_METRICS

SKILLS = frozenset(
    {
        "overall", "attack", "defence", "strength", "hitpoints", "ranged", "prayer",
        "magic", "cooking", "woodcutting", "fletching", "fishing", "firemaking",
        "crafting", "smithing", "mining", "herblore", "agility", "thieving",
        "slayer", "farming", "runecrafting", "hunter", "construction", "sailing",
    }
)  # fmt: skip
_BY_NAME = {
    name.lower(): slug
    for slug, (name, _) in {**_BOSS_METRICS, **_ACTIVITY_METRICS}.items()
}

TrackedKey = tuple[str, str]


def metric_for(name: str) -> str | None:
    """The WOM metric slug a card entry name tracks, or None for one WOM lacks."""
    key = name.strip().lower()
    return key if key in SKILLS else _BY_NAME.get(key)


def tracked_entries(template: FrenzyTemplate) -> dict[TrackedKey, str]:
    """Each activity and milestone WOM tracks, as (kind, name), with its metric."""
    named = [("activity", a.get("name", "")) for a in template.activities or []] + [
        ("milestone", m.get("name", ""))
        for entries in (template.milestones or {}).values()
        for m in entries
    ]
    return {(kind, name): m for kind, name in named if (m := metric_for(name))}

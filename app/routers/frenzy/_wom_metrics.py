"""The Wise Old Man metric of a frenzy activity or milestone, found by its name."""

from __future__ import annotations

import wom
from loguru import logger

from app.db.models import FrenzyTemplate

from ._constants import _ACTIVITY_METRICS, _BOSS_METRICS

SKILLS = frozenset(m.value for m in wom.Skills)
WOM_METRICS = frozenset(m.value for m in wom.Metric)
_BY_NAME = {
    name.lower(): slug
    for table in (_BOSS_METRICS, _ACTIVITY_METRICS)
    for slug, (name, _) in table.items()
}

GROUP_SEPARATOR = " / "
GROUP_MAX = 3

TrackedKey = tuple[str, str]


def metric_for(name: str) -> str | None:
    """The WOM metric slug a card entry name tracks, or None for one WOM lacks."""
    key = name.strip().lower()
    return key if key in SKILLS else _BY_NAME.get(key)


def metrics_for(name: str) -> tuple[str, ...]:
    """The WOM metrics an entry counts: one per boss of a group such as
    `Callisto / Artio`, one for a single name, none when WOM lacks any part."""
    metrics = [metric_for(part) for part in name.split(GROUP_SEPARATOR)]
    found = tuple(m for m in metrics if m is not None)
    return found if len(found) == len(metrics) else ()


def known_metrics(names: list[str]) -> set[str]:
    """The names that are WOM metrics. Each other name is logged and left out.

    WOM refuses a whole competition edit for one unknown metric, so a stored old
    name must not reach it.
    """
    unknown = sorted(set(names) - WOM_METRICS)
    if unknown:
        logger.warning("frenzy wom metrics: not WOM metrics, left out: {}", unknown)
    return set(names) & WOM_METRICS


def tracked_entries(template: FrenzyTemplate) -> dict[TrackedKey, tuple[str, ...]]:
    """Each activity and milestone WOM tracks, as (kind, name), with its metrics."""
    named = [("activity", a.get("name", "")) for a in template.activities or []] + [
        ("milestone", m.get("name", ""))
        for entries in (template.milestones or {}).values()
        for m in entries
    ]
    return {(kind, name): m for kind, name in named if (m := metrics_for(name))}

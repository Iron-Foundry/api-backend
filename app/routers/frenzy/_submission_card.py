"""The check that a submission names an entry on its event's card.

Scoring reads `tier`, `source_name` and `item_name` of an item, and `name` and
`value` of an activity or a milestone. A payload without them cannot be scored.
An activity or a milestone that Wise Old Man tracks takes no submission.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.db.models import FrenzyTemplate

from ._wom_metrics import metric_for

WOM_TRACKED = "Wise Old Man tracks this entry. It counts from the linked competition."


def _named(entries: list[Any], name: object) -> Mapping[str, Any] | None:
    return next((e for e in entries if e.get("name") == name), None)


def _is_count(value: object, least: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= least


def _item_problem(tiers: Mapping[str, Any], payload: Mapping[str, Any]) -> str | None:
    tier_name = payload.get("tier")
    tier = tiers.get(tier_name) if isinstance(tier_name, str) else None
    if not isinstance(tier, Mapping):
        return "The tier is not on the card."
    source = _named(tier.get("sources", []), payload.get("source_name"))
    if source is None:
        return "The source is not in that tier."
    if _named(source.get("items", []), payload.get("item_name")) is None:
        return "The item is not on that source."
    if not _is_count(payload.get("quantity", 1), 1):
        return "The quantity must be a whole number of 1 or more."
    return None


def _milestone_entries(milestones: Mapping[str, Any]) -> list[Any]:
    return [entry for entries in milestones.values() for entry in entries]


def _entry_problem(entries: list[Any], payload: Mapping[str, Any]) -> str | None:
    name = payload.get("name")
    if _named(entries, name) is None:
        return "The name is not on the card."
    if isinstance(name, str) and metric_for(name) is not None:
        return WOM_TRACKED
    if not _is_count(payload.get("value"), 0):
        return "The value must be a whole number of 0 or more."
    return None


def plan_entry_problem(
    template: FrenzyTemplate, tier_name: str, source_name: str, item_name: str | None
) -> str | None:
    """Why a card source, or an item on it, is not on the card; None when it is."""
    tier = (template.tiers or {}).get(tier_name)
    if not isinstance(tier, Mapping):
        return "The tier is not on the card."
    source = _named(tier.get("sources", []), source_name)
    if source is None:
        return "The source is not in that tier."
    if item_name is not None and _named(source.get("items", []), item_name) is None:
        return "The item is not on that source."
    return None


def card_problem(
    template: FrenzyTemplate, submission_type: str, payload: Mapping[str, Any]
) -> str | None:
    """Why the payload does not name a card entry, or None when it does."""
    if submission_type == "item":
        return _item_problem(template.tiers or {}, payload)
    if submission_type == "activity":
        return _entry_problem(list(template.activities or []), payload)
    return _entry_problem(_milestone_entries(template.milestones or {}), payload)

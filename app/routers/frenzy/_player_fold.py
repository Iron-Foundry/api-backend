"""The team progress and each player's weights, one approved submission at a time.

A card's points, its multipliers and frenzy factor included, split by each player's
own item points on that card. An activity or milestone tier splits by each player's
own value. The shares add up to the team total.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from app.db.models import FrenzySubmission, FrenzyTemplate

from ._scoring import _calc_item_points, _calc_tier_entry_points, card_points

Card = tuple[str, str]
Values = dict[str, dict[int, int]]


def _card_item(
    template: FrenzyTemplate, tier: str, card: str, name: str
) -> dict[str, Any] | None:
    for source in (template.tiers or {}).get(tier, {}).get("sources", []):
        if source.get("name") == card:
            for item in source.get("items", []):
                if item.get("name") == name:
                    return item
    return None


def _split(points: float, weights: Mapping[str, float]) -> dict[str, float]:
    total = sum(weights.values())
    if total <= 0:
        return {}
    return {rsn: points * w / total for rsn, w in weights.items() if w > 0}


def _add_into(totals: dict[str, float], shares: Mapping[str, float]) -> None:
    for rsn, pts in shares.items():
        totals[rsn] = totals.get(rsn, 0.0) + pts


@dataclass
class PlayerFold:
    """The team progress and each player's weights after the submissions added.

    Add the submissions in the order the drops came in: a copy past an item's
    duplicate limit scores nothing, so the order decides who holds the points.
    """

    item_progress: dict[str, int] = field(default_factory=dict)
    card_weights: dict[Card, dict[str, float]] = field(default_factory=dict)
    activity_values: Values = field(default_factory=dict)
    milestone_values: Values = field(default_factory=dict)
    rsn_of: dict[int, str] = field(default_factory=dict)

    def add(self, template: FrenzyTemplate, sub: FrenzySubmission) -> None:
        """Fold one approved submission into the progress and the weights."""
        p = sub.payload or {}
        self.rsn_of[sub.discord_user_id] = sub.player_rsn
        if sub.submission_type == "item":
            self._add_item(template, sub.player_rsn, p)
        elif sub.submission_type in ("activity", "milestone"):
            values = (
                self.activity_values
                if sub.submission_type == "activity"
                else self.milestone_values
            )
            best = values.setdefault(p["name"], {})
            uid = sub.discord_user_id
            best[uid] = max(best.get(uid, 0), p.get("value", 0))

    def _add_item(self, template: FrenzyTemplate, rsn: str, p: dict[str, Any]) -> None:
        tier, card, name = p["tier"], p["source_name"], p["item_name"]
        key = f"{tier}.{card}.{name}"
        before = self.item_progress.get(key, 0)
        self.item_progress[key] = before + p.get("quantity", 1)
        item = _card_item(template, tier, card, name)
        if item is None:
            return
        gain = _calc_item_points(item, self.item_progress[key])
        gain -= _calc_item_points(item, before)
        if gain > 0:
            weights = self.card_weights.setdefault((tier, card), {})
            weights[rsn] = weights.get(rsn, 0.0) + gain

    def progress(self, values: Values) -> dict[str, int]:
        """The team's value per entry: the sum of each player's best."""
        return {name: sum(best.values()) for name, best in values.items()}

    def _value_weights(self, best: Mapping[int, int]) -> dict[str, float]:
        weights: dict[str, float] = {}
        for uid, value in best.items():
            rsn = self.rsn_of[uid]
            weights[rsn] = weights.get(rsn, 0.0) + value
        return weights

    def entry_split(
        self, entries: Sequence[dict[str, Any]], values: Values, skip: Collection[str]
    ) -> list[tuple[str, dict[str, float]]]:
        """Each submitted entry's name and each player's points from it."""
        out: list[tuple[str, dict[str, float]]] = []
        for entry in entries:
            name = entry.get("name", "")
            if name in skip:
                continue
            best = values.get(name, {})
            pts = _calc_tier_entry_points(entry, sum(best.values()))
            out.append((name, _split(pts, self._value_weights(best))))
        return out

    def _entry_shares(
        self, entries: Sequence[dict[str, Any]], values: Values, skip: Collection[str]
    ) -> dict[str, float]:
        totals: dict[str, float] = {}
        for _name, shares in self.entry_split(entries, values, skip):
            _add_into(totals, shares)
        return totals

    def player_totals(
        self, template: FrenzyTemplate, skip: Collection[str] = ()
    ) -> dict[str, float]:
        """Each player's share of the team's points from the submissions.

        `skip` names the entries Wise Old Man tracks; `_wom_shares` splits those.
        """
        totals: dict[str, float] = {}
        for card, pts in card_points(template, self.item_progress).items():
            _add_into(totals, _split(pts, self.card_weights.get(card, {})))
        milestones = [
            e for group in (template.milestones or {}).values() for e in group
        ]
        activities = template.activities or []
        _add_into(totals, self._entry_shares(activities, self.activity_values, skip))
        _add_into(totals, self._entry_shares(milestones, self.milestone_values, skip))
        return totals

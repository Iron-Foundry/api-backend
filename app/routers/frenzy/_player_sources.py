"""Each player's points by source and by kind, for the frenzy player cards.

A card's share splits into its own item points, the multiplier part and the frenzy
part. An activity or milestone share is all of its one kind. The parts of all of a
player's sources add up to the player's share in `player_points`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.db.models import FrenzySubmission, FrenzyTemplate

from ._multipliers import unlocked_factors
from ._player_fold import PlayerFold, _split
from ._player_points import obtained_order
from ._scoring import FRENZY_FACTOR, card_points, is_frenzy_card
from ._wom_shares import tracked_names, wom_entry_shares

Source = dict[str, Any]
GOAL_KIND = {"activity": "activities", "milestone": "milestones"}


def _source(template: FrenzyTemplate, tier: str, card: str) -> dict[str, Any]:
    sources = (template.tiers or {}).get(tier, {}).get("sources", [])
    return next((s for s in sources if s.get("name") == card), {})


def card_parts(share: float, multiplier: float, frenzy: float) -> dict[str, float]:
    """One player's card share as its item points, multiplier part and frenzy part."""
    items = share / (multiplier * frenzy)
    return {
        "items": items,
        "multipliers": items * (multiplier - 1),
        "frenzy": share - items * multiplier,
    }


def _cards(template: FrenzyTemplate, fold: PlayerFold) -> list[tuple[str, Source]]:
    factors = unlocked_factors(template, fold.item_progress)
    out: list[tuple[str, Source]] = []
    for (tier, card), pts in card_points(template, fold.item_progress).items():
        source = _source(template, tier, card)
        frenzy = (
            FRENZY_FACTOR if is_frenzy_card(tier, source, fold.item_progress) else 1.0
        )
        weights = fold.card_weights.get((tier, card), {})
        for rsn, share in _split(pts, weights).items():
            parts = card_parts(share, factors.get(card, 1.0), frenzy)
            out.append((rsn, {"name": card, "group": "card", "parts": parts}))
    return out


def _goals(
    template: FrenzyTemplate, fold: PlayerFold, wom: Mapping[str, Any]
) -> list[tuple[str, Source]]:
    skip = tracked_names(wom)
    milestones = [e for group in (template.milestones or {}).values() for e in group]
    split = [
        (
            "activity",
            fold.entry_split(template.activities or [], fold.activity_values, skip),
        ),
        ("milestone", fold.entry_split(milestones, fold.milestone_values, skip)),
    ]
    entries = [(kind, name, shares) for kind, rows in split for name, shares in rows]
    entries += wom_entry_shares(template, wom)
    return [
        (rsn, {"name": name, "group": kind, "parts": {GOAL_KIND[kind]: share}})
        for kind, name, shares in entries
        for rsn, share in shares.items()
    ]


def player_sources(
    template: FrenzyTemplate,
    subs: Sequence[FrenzySubmission],
    wom: Mapping[str, Any],
) -> dict[str, list[Source]]:
    """Each player's sources with points, each with its points by kind."""
    fold = PlayerFold()
    for sub in obtained_order(subs):
        fold.add(template, sub)
    out: dict[str, list[Source]] = {}
    for rsn, source in _cards(template, fold) + _goals(template, fold, wom):
        parts = {kind: pts for kind, pts in source["parts"].items() if pts > 1e-9}
        if parts:
            out.setdefault(rsn, []).append({**source, "parts": parts})
    return out

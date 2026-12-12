"""A submission payload must name an entry on the event's card."""

from __future__ import annotations

from typing import Any

import pytest

from app.db.models import FrenzyTemplate
from app.routers.frenzy._submission_card import WOM_TRACKED, card_problem
from app.tests._frenzy_card import ACTIVITIES, MILESTONES, TIERS

CARD = FrenzyTemplate(tiers=TIERS, activities=ACTIVITIES, milestones=MILESTONES)
HEAD = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Vorkath's head"}


@pytest.mark.parametrize(
    ("kind", "payload", "problem"),
    [
        ("item", HEAD, None),
        ("item", {**HEAD, "quantity": 2}, None),
        ("item", {**HEAD, "tier": "Tier 9"}, "The tier is not on the card."),
        ("item", {**HEAD, "source_name": "Zulrah"}, "The item is not on that source."),
        ("item", {**HEAD, "source_name": "Zuk"}, "The source is not in that tier."),
        (
            "item",
            {**HEAD, "quantity": 0},
            "The quantity must be a whole number of 1 or more.",
        ),
        ("item", {"source_name": "Vorkath"}, "The tier is not on the card."),
        ("activity", {"name": "Barbarian Assault", "value": 0}, None),
        ("activity", {"name": "Tempoross", "value": 3}, "The name is not on the card."),
        ("activity", {"name": "Wintertodt", "value": 3}, WOM_TRACKED),
        (
            "activity",
            {"name": "Barbarian Assault"},
            "The value must be a whole number of 0 or more.",
        ),
        ("milestone", {"name": "Total level", "value": 1500}, None),
        (
            "milestone",
            {"name": "Total level", "value": True},
            "The value must be a whole number of 0 or more.",
        ),
    ],
)
def test_payload_names_a_card_entry(
    kind: str, payload: dict[str, Any], problem: str | None
) -> None:
    assert card_problem(CARD, kind, payload) == problem

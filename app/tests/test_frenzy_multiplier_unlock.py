"""A frenzy multiplier unlocks on one of each required item, whatever the card asks for."""

from __future__ import annotations

import pytest

from app.db.models import FrenzyTemplate
from app.routers.frenzy._multipliers import unlocked_factors


def _template() -> FrenzyTemplate:
    def item(name: str) -> dict[str, object]:
        return {"name": name, "points": 100, "required": 3, "duplicate_required": 1}

    return FrenzyTemplate(
        tiers={
            "Tier 1": {
                "order": 0,
                "sources": [{"name": "Giant Mole", "items": [item("Mole claw")]}],
            },
            "Tier 2": {
                "order": 1,
                "sources": [{"name": "Pets", "items": [item("Baby Mole")]}],
            },
        },
        multipliers=[
            {
                "name": "Moletiplier",
                "affects": ["Giant Mole"],
                "factor": 1.5,
                "requirement": ["Baby Mole", "Mole claw"],
            }
        ],
    )


@pytest.mark.parametrize(
    ("progress", "factors"),
    [
        (
            {"Tier 2.Pets.Baby Mole": 1, "Tier 1.Giant Mole.Mole claw": 1},
            {"Giant Mole": 1.5},
        ),
        ({"Tier 2.Pets.Baby Mole": 1}, {}),
        ({}, {}),
    ],
)
def test_one_of_each_item_unlocks(
    progress: dict[str, int], factors: dict[str, float]
) -> None:
    assert unlocked_factors(_template(), progress) == factors

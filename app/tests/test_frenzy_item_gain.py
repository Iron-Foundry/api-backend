"""The points one approved frenzy item adds to its team's total."""

from __future__ import annotations

from typing import Any

import pytest

from app.db.models import FrenzyTeam, FrenzyTemplate
from app.routers.frenzy._item_gain import item_gain

TEMPLATE = FrenzyTemplate(
    tiers={
        "Easy": {
            "order": 0,
            "sources": [
                {
                    "name": "Barrows Chests",
                    "items": [
                        {"name": "Ahrim's staff", "points": 100},
                        {"name": "Karil's coif", "points": 100},
                    ],
                }
            ],
        }
    },
    multipliers=[],
    activities=[],
    milestones={},
)
STAFF = "Easy.Barrows Chests.Ahrim's staff"
COIF = "Easy.Barrows Chests.Karil's coif"


def _payload(item: str) -> dict[str, Any]:
    return {"tier": "Easy", "source_name": "Barrows Chests", "item_name": item}


@pytest.mark.parametrize(
    ("progress", "item", "gain"),
    [
        ({STAFF: 1}, "Ahrim's staff", 100),
        ({STAFF: 1, COIF: 1}, "Karil's coif", 150),
        ({STAFF: 3}, "Ahrim's staff", 0),
    ],
    ids=["first-copy", "completes-frenzy-card", "past-the-duplicates"],
)
def test_gain_counts_bonus_and_caps(
    progress: dict[str, int], item: str, gain: int
) -> None:
    team = FrenzyTeam(
        item_progress=progress, activity_progress={}, milestone_progress={}
    )

    assert item_gain(TEMPLATE, team, _payload(item)) == gain

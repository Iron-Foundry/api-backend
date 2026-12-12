"""An activity or a milestone scores each reached tier's own points."""

from __future__ import annotations

import pytest

from app.routers.frenzy._scoring import _calc_tier_entry_points

VORKATH = {
    "name": "Vorkath",
    "tier1": 50,
    "tier2": 150,
    "tier3": 300,
    "tier4": 500,
    "tier1_points": 16,
    "tier2_points": 47,
    "tier3_points": 94,
    "tier4_points": 156,
    "multiplier": 1.5,
}


@pytest.mark.parametrize(
    ("kills", "points"),
    [(49, 0), (50, 16), (299, 63), (300, 157), (500, 470)],
)
def test_reached_tiers_sum_their_points(kills: int, points: int) -> None:
    assert _calc_tier_entry_points(VORKATH, kills) == points

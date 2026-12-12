"""Migration 0080 moves a point_step into four tier points and back."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

MIGRATION = (
    Path(__file__).parents[2] / "alembic" / "versions" / "0080_frenzy_tier_points.py"
)
ENTRY = {"name": "Wintertodt", "tier1": 10, "point_step": 5, "multiplier": 2}


def _migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0080", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_point_step_round_trips_through_tiers() -> None:
    migration = _migration()

    upgraded = migration._to_tier_points(ENTRY)

    assert upgraded == {
        "name": "Wintertodt",
        "tier1": 10,
        "multiplier": 2,
        "tier1_points": 5,
        "tier2_points": 5,
        "tier3_points": 5,
        "tier4_points": 5,
    }
    assert migration._to_point_step(upgraded) == ENTRY

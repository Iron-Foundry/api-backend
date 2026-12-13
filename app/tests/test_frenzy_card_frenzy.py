"""A card goes Frenzy once each of its items has one copy, and scores 1.25 times."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.db.models import FrenzyTemplate
from app.routers.frenzy._scoring import FRENZY_FACTOR, _tier_points, is_frenzy_card

_FIXTURE = Path(__file__).resolve().parents[3] / "fixtures" / "frenzy_card_frenzy.json"


def _cases() -> list[dict[str, Any]]:
    if not _FIXTURE.exists():
        return []
    return json.loads(_FIXTURE.read_text())["cases"]


def _progress(case: dict[str, Any]) -> dict[str, int]:
    return {f"Easy.Card.{name}": n for name, n in case["obtained"].items()}


@pytest.mark.skipif(not _FIXTURE.exists(), reason="root fixtures/ not present")
def test_factor_matches_shared_fixture() -> None:
    assert json.loads(_FIXTURE.read_text())["factor"] == FRENZY_FACTOR


@pytest.mark.parametrize("case", _cases())
def test_card_frenzy_matches_shared_fixture(case: dict[str, Any]) -> None:
    card = {"name": "Card", "items": case["items"]}
    template = FrenzyTemplate(tiers={"Easy": {"sources": [card]}}, multipliers=[])
    assert is_frenzy_card("Easy", card, _progress(case)) == case["frenzy"]
    assert _tier_points(template, _progress(case))["Easy"] == case["card_points"]

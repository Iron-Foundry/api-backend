"""A card's multiplier and Frenzy bonus go to each player by their own items on it.

Each player's share of a card is their own item points on it times the card's
factor. The player who unlocks a multiplier or completes the card gets only
their own share.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.db.models import FrenzySubmission, FrenzyTemplate
from app.routers.frenzy._player_points import player_points

START = datetime(2026, 12, 1, tzinfo=UTC)
USERS = {"Alice": 1, "Bob": 2, "Cara": 3}


def _item(name: str, points: int) -> dict[str, object]:
    return {"name": name, "points": points, "required": 1, "duplicate_required": 0}


def _template(multiplier: bool) -> FrenzyTemplate:
    boss = [_item("Claw", 100), _item("Skin", 40), _item("Tooth", 60)]
    return FrenzyTemplate(
        tiers={
            "Tier 1": {"order": 0, "sources": [{"name": "Boss", "items": boss}]},
            "Tier 2": {
                "order": 1,
                "sources": [
                    {"name": "Pets", "items": [_item("Pet", 10), _item("Egg", 10)]}
                ],
            },
        },
        multipliers=(
            [{"affects": ["Boss"], "factor": 2, "requirement": ["Pet"]}]
            if multiplier
            else []
        ),
        activities=[],
        milestones={},
    )


def _drop(rsn: str, minute: int, item: str) -> FrenzySubmission:
    tier, card = ("Tier 2", "Pets") if item in ("Pet", "Egg") else ("Tier 1", "Boss")
    return FrenzySubmission(
        id=minute,
        player_rsn=rsn,
        discord_user_id=USERS[rsn],
        submission_type="item",
        payload={"tier": tier, "source_name": card, "item_name": item, "quantity": 1},
        submitted_at=START + timedelta(minutes=minute),
    )


@pytest.mark.parametrize(
    ("multiplier", "expected"),
    [
        (False, {"Alice": 125.0, "Bob": 50.0, "Cara": 75.0}),
        (True, {"Alice": 250.0, "Bob": 100.0, "Cara": 150.0 + 10.0}),
    ],
    ids=["frenzy only", "frenzy and multiplier"],
)
def test_bonus_follows_own_items(multiplier: bool, expected: dict[str, float]) -> None:
    subs = [
        _drop("Alice", 1, "Claw"),
        _drop("Bob", 2, "Skin"),
        _drop("Cara", 3, "Tooth"),
    ]
    if multiplier:
        subs.append(_drop("Cara", 4, "Pet"))

    assert player_points(_template(multiplier), subs, {}) == pytest.approx(expected)


def test_unlock_alone_earns_no_bonus() -> None:
    subs = [_drop("Alice", 1, "Claw"), _drop("Bob", 2, "Pet")]

    totals = player_points(_template(True), subs, {})

    assert totals == pytest.approx({"Alice": 200.0, "Bob": 10.0})

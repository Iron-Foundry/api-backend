"""A card bonus or a goal tier splits by each player's share, never to the submitter."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.db.models import FrenzySubmission, FrenzyTemplate
from app.routers.frenzy._player_points import player_points, player_steps
from app.routers.frenzy._scoring import _compute_scores_from_progress


def _item(name: str, points: int) -> dict[str, object]:
    return {"name": name, "points": points, "required": 1, "duplicate_required": 0}


def _template() -> FrenzyTemplate:
    tiers = {"tier1": 10, "tier2": 100, "tier3": 200, "tier4": 300}
    return FrenzyTemplate(
        tiers={
            "Tier 1": {
                "order": 0,
                "sources": [
                    {
                        "name": "Giant Mole",
                        "items": [_item("Mole claw", 100), _item("Mole skin", 100)],
                    }
                ],
            },
            "Tier 2": {
                "order": 1,
                "sources": [{"name": "Pets", "items": [_item("Baby mole", 50)]}],
            },
        },
        multipliers=[
            {"affects": ["Giant Mole"], "factor": 2, "requirement": ["Baby mole"]}
        ],
        activities=[],
        milestones={"Bossing": [{"name": "Mole kills", **tiers, "tier1_points": 100}]},
    )


START = datetime(2026, 12, 1, tzinfo=UTC)


def _drop(
    rsn: str, minute: int, item: str = "Mole claw", sub_id: int = 0
) -> FrenzySubmission:
    tier, card = ("Tier 2", "Pets") if item == "Baby mole" else ("Tier 1", "Giant Mole")
    payload = {"tier": tier, "source_name": card, "item_name": item, "quantity": 1}
    return _submission(rsn, minute, "item", payload, sub_id)


def _kills(rsn: str, minute: int, value: int) -> FrenzySubmission:
    payload = {"name": "Mole kills", "value": value}
    return _submission(rsn, minute, "milestone", payload)


def _submission(
    rsn: str, minute: int, kind: str, payload: dict[str, object], sub_id: int = 0
) -> FrenzySubmission:
    return FrenzySubmission(
        id=sub_id or minute,
        player_rsn=rsn,
        discord_user_id={"Alice": 1, "Bob": 2}[rsn],
        submission_type=kind,
        payload=payload,
        submitted_at=START + timedelta(minutes=minute),
    )


def _submissions() -> list[FrenzySubmission]:
    return [
        _drop("Alice", 1),
        _drop("Bob", 2, "Baby mole"),
        _drop("Bob", 3, "Mole skin"),
        _kills("Alice", 4, 6),
        _kills("Bob", 5, 4),
    ]


def test_bonus_splits_by_each_share() -> None:
    expected = [
        {"Alice": 100},
        {"Alice": 100, "Bob": 63},
        {"Alice": 50, "Bob": 250},
        {},
        {"Alice": 60, "Bob": 40},
    ]
    steps = player_steps(_template(), _submissions())
    assert steps == [pytest.approx(step) for step in expected]


def test_shares_add_up_to_team_total() -> None:
    progress = {
        "Tier 1.Giant Mole.Mole claw": 1,
        "Tier 1.Giant Mole.Mole skin": 1,
        "Tier 2.Pets.Baby mole": 1,
    }
    team = _compute_scores_from_progress(_template(), progress, {}, {"Mole kills": 10})
    totals = player_points(_template(), _submissions(), {})
    assert sum(totals.values()) == pytest.approx(team["total"])


def test_wom_milestone_splits_by_own_gain() -> None:
    wom = {
        "activity": {},
        "milestone": {"Mole kills": 10},
        "players": {
            "Alice": {"activity": {}, "milestone": {"Mole kills": 7}},
            "Bob": {"activity": {}, "milestone": {"Mole kills": 3}},
        },
    }
    subs = [*_submissions()[:3], _kills("Bob", 6, 99)]
    progress = {
        "Tier 1.Giant Mole.Mole claw": 1,
        "Tier 1.Giant Mole.Mole skin": 1,
        "Tier 2.Pets.Baby mole": 1,
    }
    team = _compute_scores_from_progress(_template(), progress, {}, {"Mole kills": 10})

    totals = player_points(_template(), subs, wom)

    assert sum(totals.values()) == pytest.approx(team["total"])
    assert totals == pytest.approx({"Alice": 250 + 70, "Bob": 313 + 30})


@pytest.mark.parametrize(
    ("alice", "bob"),
    [
        ((1, 0), (2, 0)),
        ((5, 7), (5, 9)),
    ],
    ids=["earlier drop", "same time, first stored"],
)
def test_first_obtained_copy_scores(
    alice: tuple[int, int], bob: tuple[int, int]
) -> None:
    subs = [
        _drop("Bob", bob[0], sub_id=bob[1]),
        _drop("Alice", alice[0], sub_id=alice[1]),
    ]
    assert player_points(_template(), subs, {}) == pytest.approx({"Alice": 100})

"""A player card splits each player's points by source and kind, and they add up."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from app.db.models import FrenzySubmission, FrenzyTemplate
from app.routers.frenzy._player_points import player_points
from app.routers.frenzy._player_sources import player_sources

START = datetime(2026, 12, 1, tzinfo=UTC)
WOM = {
    "activity": {},
    "milestone": {"Mole kills": 10},
    "players": {
        "Alice": {"activity": {}, "milestone": {"Mole kills": 7}},
        "Bob": {"activity": {}, "milestone": {"Mole kills": 3}},
    },
}


def _item(name: str, points: int) -> dict[str, Any]:
    return {"name": name, "points": points, "required": 1, "duplicate_required": 0}


def _template() -> FrenzyTemplate:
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
        activities=[{"name": "Wintertodt", "tier1": 5, "tier1_points": 20}],
        milestones={
            "Bossing": [{"name": "Mole kills", "tier1": 10, "tier1_points": 100}]
        },
    )


def _sub(rsn: str, minute: int, kind: str, payload: dict[str, Any]) -> FrenzySubmission:
    return FrenzySubmission(
        id=minute,
        player_rsn=rsn,
        discord_user_id={"Alice": 1, "Bob": 2}[rsn],
        submission_type=kind,
        payload=payload,
        submitted_at=START + timedelta(minutes=minute),
    )


def _drop(rsn: str, minute: int, item: str) -> FrenzySubmission:
    tier, card = ("Tier 2", "Pets") if item == "Baby mole" else ("Tier 1", "Giant Mole")
    payload = {"tier": tier, "source_name": card, "item_name": item, "quantity": 1}
    return _sub(rsn, minute, "item", payload)


def _subs() -> list[FrenzySubmission]:
    return [
        _drop("Alice", 1, "Mole claw"),
        _drop("Bob", 2, "Baby mole"),
        _drop("Bob", 3, "Mole skin"),
        _sub("Alice", 4, "activity", {"name": "Wintertodt", "value": 5}),
    ]


def _by_source(sources: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    return {s["name"]: s["parts"] for s in sources}


@pytest.mark.parametrize("wom", [{}, WOM], ids=["submissions only", "with WOM"])
def test_sources_add_up_to_player_points(wom: dict[str, Any]) -> None:
    sources = player_sources(_template(), _subs(), wom)
    totals = {
        rsn: sum(pts for s in rows for pts in s["parts"].values())
        for rsn, rows in sources.items()
    }
    assert totals == pytest.approx(player_points(_template(), _subs(), wom))


def test_card_share_splits_into_its_kinds() -> None:
    alice = _by_source(player_sources(_template(), _subs(), {})["Alice"])

    assert alice["Giant Mole"] == pytest.approx(
        {"items": 100, "multipliers": 100, "frenzy": 50}
    )
    assert alice["Wintertodt"] == pytest.approx({"activities": 20})


def test_wom_entry_counts_as_its_kind() -> None:
    sources = player_sources(_template(), _subs(), WOM)
    alice = {s["name"]: s for s in sources["Alice"]}

    assert alice["Mole kills"]["group"] == "milestone"
    assert alice["Mole kills"]["parts"] == pytest.approx({"milestones": 70})

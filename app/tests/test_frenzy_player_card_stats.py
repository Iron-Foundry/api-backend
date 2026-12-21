"""The player card stats: Stockholm event days, daily gains, luck and kill counts."""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from app.services.frenzy_player_cards.stats import (
    card_kc,
    event_days,
    luck,
    per_day,
    points_per_day,
)

VORKATH = {"name": "Vorkath", "items": [{"name": "Head", "drop_denom": 50}]}
PETS = {"name": "Pets", "items": [{"name": "Baby mole", "drop_denom": 3000}]}


@pytest.mark.parametrize(
    ("end", "last"),
    [
        (datetime(2026, 12, 20, 22, 59, tzinfo=UTC), date(2026, 12, 20)),
        (datetime(2026, 12, 20, 23, 30, tzinfo=UTC), date(2026, 12, 21)),
    ],
    ids=["before Stockholm midnight", "after Stockholm midnight"],
)
def test_event_days_are_stockholm_days(end: datetime, last: date) -> None:
    days = event_days(datetime(2026, 12, 11, 15, tzinfo=UTC), end)
    assert (days[0], days[-1]) == (date(2026, 12, 11), last)


def test_day_without_update_carries_its_gain() -> None:
    assert per_day(10.0, [12.0, None, 15.5, 15.5]) == [2.0, 0.0, 3.5, 0.0]


def test_points_land_on_the_stockholm_day() -> None:
    days = [date(2026, 12, 11), date(2026, 12, 12)]
    gains = [
        (datetime(2026, 12, 11, 22, 30, tzinfo=UTC), 40.0),
        (datetime(2026, 12, 11, 23, 30, tzinfo=UTC), 60.0),
    ]
    assert points_per_day(gains, days) == [40, 60]


@pytest.mark.parametrize(
    ("kills", "drops", "expected"),
    [
        (100, {"Vorkath": 3}, {"drops": 3, "expected": 2.0, "ratio": 1.5}),
        (100, {}, {"drops": 0, "expected": 2.0, "ratio": 0.0}),
        (0, {"Vorkath": 1}, {"drops": 1, "expected": 0.0, "ratio": None}),
    ],
    ids=["lucky", "dry", "no kills"],
)
def test_luck_counts_drops_against_kills(
    kills: int, drops: dict[str, int], expected: dict[str, object]
) -> None:
    def gained(metric: str) -> float | None:
        return kills if metric == "vorkath" else None

    assert luck([VORKATH, PETS], gained, drops) == expected


def test_kc_is_none_without_a_metric() -> None:
    def end(metric: str) -> float | None:
        return 812 if metric == "vorkath" else None

    sources = {"Vorkath": VORKATH, "Pets": PETS}
    assert card_kc(["Vorkath", "Pets"], sources, end) == [
        {"card": "Vorkath", "kc": 812},
        {"card": "Pets", "kc": None},
    ]

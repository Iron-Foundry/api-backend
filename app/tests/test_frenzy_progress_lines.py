"""The clan lines for finished multipliers and Frenzy cards, and for climbs."""

from __future__ import annotations

from typing import Any

import pytest

from app.routers.frenzy._progress_lines import progress_lines

SENDER = "<col=c95f00>Frenzy:</col>"


def _team(
    name: str,
    points: int,
    multipliers: list[str] | None = None,
    frenzy: list[list[str]] | None = None,
) -> dict[str, Any]:
    return {
        "name": name,
        "points": points,
        "multipliers": multipliers or [],
        "frenzy": frenzy or [],
    }


@pytest.mark.parametrize(
    ("previous", "current", "lines"),
    [
        (
            {"1": _team("Anvil", 0)},
            {"1": _team("Anvil", 75, ["Fang bonus"], [["Tier 1", "Vorkath"]])},
            [
                f"{SENDER} Anvil finished the Fang bonus multiplier",
                f"{SENDER} Anvil finished Frenzy on Vorkath (Tier 1)",
            ],
        ),
        (
            {"1": _team("Anvil", 75, ["Fang bonus"], [["Tier 1", "Vorkath"]])},
            {"1": _team("Anvil", 90, ["Fang bonus"], [["Tier 1", "Vorkath"]])},
            [],
        ),
        (
            {"1": _team("Anvil", 0), "2": _team("Bellows", 0)},
            {"1": _team("Anvil", 10), "2": _team("Bellows", 0)},
            [],
        ),
        (
            {"1": _team("Anvil", 10), "2": _team("Bellows", 50)},
            {"1": _team("Anvil", 40), "2": _team("Bellows", 50)},
            [],
        ),
        (
            {"1": _team("Anvil", 30), "2": _team("Bellows", 50)},
            {"1": _team("Anvil", 30), "2": _team("Bellows", 20)},
            [],
        ),
        (
            {"1": _team("Anvil", 60), "2": _team("Bellows", 40), "3": _team("Cog", 50)},
            {"1": _team("Anvil", 60), "2": _team("Bellows", 70), "3": _team("Cog", 50)},
            [f"{SENDER} Bellows passed Anvil and Cog and are now #1"],
        ),
        (
            {"1": _team("Anvil", 60), "2": _team("Bellows", 40), "3": _team("Cog", 50)},
            {"1": _team("Anvil", 60), "2": _team("Bellows", 55), "3": _team("Cog", 50)},
            [f"{SENDER} Bellows passed Cog and are now #2"],
        ),
    ],
)
def test_lines_follow_the_change(
    previous: dict[str, Any], current: dict[str, Any], lines: list[str]
) -> None:
    assert progress_lines(previous, current) == lines

"""Which cards a template save renames, and where their drop keys move."""

from __future__ import annotations

from typing import Any

import pytest

from app.routers.frenzy._template_renames import card_renames, renamed_progress


def _tier(name: str, cards: dict[str, list[str]]) -> dict[str, Any]:
    sources = [
        {"name": card, "items": [{"name": item} for item in items]}
        for card, items in cards.items()
    ]
    return {name: {"sources": sources}}


SLAYER = {"Slayer Misc": ["Broken antler", "Dark bow"], "Hydra": ["Hydra's claw"]}


@pytest.mark.parametrize(
    ("new", "expected"),
    [
        (
            _tier("Slayer", {"Slayer": ["Broken antler", "Dark bow", "Drake's claw"]})
            | _tier("Other", {"Hydra": ["Hydra's claw"]}),
            {
                ("Slayer", "Slayer Misc"): ("Slayer", "Slayer"),
                ("Slayer", "Hydra"): ("Other", "Hydra"),
            },
        ),
        (_tier("Slayer", {"Hydra": ["Hydra's claw"]}), {}),
        (_tier("Slayer", {"Hydra": ["Hydra's claw"], "Kraken": ["Trident"]}), {}),
        (
            _tier(
                "Slayer",
                {"A": ["Dark bow"], "B": ["Dark bow"], "Hydra": ["Hydra's claw"]},
            ),
            {},
        ),
    ],
    ids=["renamed and moved", "removed", "unrelated card", "tie"],
)
def test_renames_need_one_clear_match(
    new: dict[str, Any], expected: dict[tuple[str, str], tuple[str, str]]
) -> None:
    assert card_renames(_tier("Slayer", SLAYER), new) == expected


def test_progress_merges_into_the_new_name() -> None:
    progress = {
        "Slayer.Slayer.Broken antler": 2,
        "Slayer.Slayer Misc.Broken antler": 7,
        "Slayer.Hydra.Hydra's claw": 1,
    }

    moved = renamed_progress(
        progress, {("Slayer", "Slayer"): ("Slayer", "Slayer Misc")}
    )

    assert moved == {
        "Slayer.Slayer Misc.Broken antler": 9,
        "Slayer.Hydra.Hydra's claw": 1,
    }

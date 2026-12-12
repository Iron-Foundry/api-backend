"""Frenzy progress from a Wise Old Man competition: the metric of an entry, a team's gains."""

from __future__ import annotations

import pytest

from app.routers.frenzy._progress import with_wom
from app.routers.frenzy._wom_gains import team_metric_gains, wom_progress
from app.routers.frenzy._wom_metrics import metric_for


@pytest.mark.parametrize(
    ("name", "metric"),
    [
        ("Vorkath", "vorkath"),
        ("Calvar'ion", "calvarion"),
        ("Sailing", "sailing"),
        ("Clue Scrolls (Hard)", "clue_scrolls_hard"),
        ("Wintertodt", "wintertodt"),
        ("Total level", None),
        ("Barbarian Assault", None),
    ],
)
def test_entry_name_maps_to_metric(name: str, metric: str | None) -> None:
    assert metric_for(name) == metric


def _player(name: str, deltas: dict[str, int], player_id: int = 0) -> dict[str, object]:
    return {
        "player": {"id": player_id, "displayName": name},
        "deltas": [{"metric": m, "values": {"gained": g}} for m, g in deltas.items()],
    }


def test_team_gains_follow_ids_and_names() -> None:
    details = {
        "participations": [
            _player("Iron Ada", {"vorkath": 12, "total": 99}),
            _player("Salt Renamed", {"vorkath": 8, "sailing": -3}, player_id=77),
            _player("Stranger", {"vorkath": 50}),
        ]
    }

    gains = team_metric_gains(details, {1: {"name:iron ada", "id:77"}, 2: set()})

    assert gains == {1: {"vorkath": 20, "sailing": 0}, 2: {}}


def test_wom_values_replace_submitted_ones() -> None:
    tracked = {
        ("milestone", "Vorkath"): "vorkath",
        ("activity", "Wintertodt"): "wintertodt",
    }
    progress = wom_progress(tracked, {"vorkath": 20})

    merged = with_wom(
        {"Vorkath": {7: 999}, "Total level": {7: 40}}, progress["milestone"]
    )

    assert progress == {"activity": {"Wintertodt": 0}, "milestone": {"Vorkath": 20}}
    assert merged == {"Total level": 40, "Vorkath": 20}

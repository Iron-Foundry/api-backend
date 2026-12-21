"""Frenzy progress from a Wise Old Man competition: the metric of an entry, a team's gains."""

from __future__ import annotations

import pytest
import wom

from app.routers.frenzy._constants import _ACTIVITY_METRICS, _BOSS_METRICS
from app.routers.frenzy._progress import with_wom
from app.routers.frenzy._wom_gains import (
    player_metric_gains,
    team_metric_gains,
    wom_progress,
)
from app.routers.frenzy._wom_metrics import metrics_for


@pytest.mark.parametrize(
    ("name", "metrics"),
    [
        ("Vorkath", ("vorkath",)),
        ("Calvar'ion", ("calvarion",)),
        ("Sailing", ("sailing",)),
        ("Clue Scrolls (Hard)", ("clue_scrolls_hard",)),
        ("Wintertodt", ("wintertodt",)),
        ("Callisto / Artio", ("callisto", "artio")),
        ("Callisto / Total level", ()),
        ("Total level", ()),
        ("Barbarian Assault", ()),
    ],
)
def test_entry_name_maps_to_metrics(name: str, metrics: tuple[str, ...]) -> None:
    assert metrics_for(name) == metrics


def test_every_picker_name_maps_to_its_metric() -> None:
    names = [
        (name, slug)
        for table in (_BOSS_METRICS, _ACTIVITY_METRICS)
        for slug, (name, _) in table.items()
    ]

    unmapped = [(n, s) for n, s in names if metrics_for(n) != (s,)]

    assert unmapped == []


def test_every_wom_boss_has_a_picker_name() -> None:
    assert sorted(b.value for b in wom.Bosses if b.value not in _BOSS_METRICS) == []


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


def test_player_gains_keep_the_signup_rsn() -> None:
    details = {
        "participations": [
            _player("Iron Ada", {"vorkath": 12}),
            _player("Salt Renamed", {"vorkath": 8}, player_id=77),
            _player("Stranger", {"vorkath": 50}),
        ]
    }
    rsn_of_key = {"name:iron ada": "Iron Ada", "id:77": "Salt"}

    assert player_metric_gains(details, rsn_of_key) == {
        "Iron Ada": {"vorkath": 12},
        "Salt": {"vorkath": 8},
    }


def test_wom_values_replace_submitted_ones() -> None:
    tracked = {
        ("milestone", "Vorkath"): ("vorkath",),
        ("milestone", "Callisto / Artio"): ("callisto", "artio"),
        ("activity", "Wintertodt"): ("wintertodt",),
    }
    progress = wom_progress(tracked, {"vorkath": 20, "callisto": 3, "artio": 5})

    merged = with_wom(
        {"Vorkath": {7: 999}, "Total level": {7: 40}}, progress["milestone"]
    )

    assert progress == {
        "activity": {"Wintertodt": 0},
        "milestone": {"Vorkath": 20, "Callisto / Artio": 8},
    }
    assert merged == {"Total level": 40, "Vorkath": 20, "Callisto / Artio": 8}

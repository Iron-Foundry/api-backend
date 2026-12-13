from __future__ import annotations

import pytest

from app.routers.clan._constants import _KC_METRICS
from app.routers.frenzy._wom_metrics import known_metrics, metric_for


@pytest.mark.parametrize(
    ("name", "metric"),
    [
        ("Kree'arra", "kreearra"),
        ("Royal Titans", "the_royal_titans"),
        ("Tombs of Amascut: Expert", "tombs_of_amascut_expert"),
        ("PvP Arena", "pvp_arena"),
        ("Nightmare Zone", None),
    ],
)
def test_card_name_maps_to_wom_metric(name: str, metric: str | None) -> None:
    assert metric_for(name) == metric


def test_stored_old_metric_name_left_out() -> None:
    assert known_metrics(["kree_arra", "vorkath"]) == {"vorkath"}


@pytest.mark.parametrize(
    ("metric", "name"),
    [("kreearra", "Kree'arra"), ("tombs_of_amascut_expert", "ToA: Expert Mode")],
)
def test_clan_kc_board_reads_wom_metric(metric: str, name: str) -> None:
    assert _KC_METRICS.get(metric) == name

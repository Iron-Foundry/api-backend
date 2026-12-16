from __future__ import annotations

import pytest

from app.services.wom_metric_names.matching import metric_rows
from app.services.wom_metric_names.runelite_source import boss_aliases, skill_aliases
from app.services.wom_metric_names.wom_source import wom_metric_names
from app.tests._wom_metric_sources import RUNELITE, WOM_ENUM, WOM_NAMES


def _alias_index() -> dict[str, set[str]]:
    rows = metric_rows(
        wom_metric_names(WOM_ENUM, WOM_NAMES),
        boss_aliases(RUNELITE),
        skill_aliases(RUNELITE),
    )
    index: dict[str, set[str]] = {}
    for row in rows:
        for alias in row.aliases:
            index.setdefault(alias, set()).add(row.metric)
    return index


@pytest.mark.parametrize(
    ("alias", "metric"),
    [
        ("calv", "calvarion"),
        ("cox cm", "chambers_of_xeric_challenge_mode"),
        ("lunar", "lunar_chests"),
        ("hmt", "theatre_of_blood_hard_mode"),
        ("cg", "the_corrupted_gauntlet"),
        ("toa entry solo", "tombs_of_amascut"),
        ("vardorvis awakened", "vardorvis"),
        ("rc", "runecrafting"),
        ("total", "overall"),
        ("easy", "clue_scrolls_easy"),
        ("chambers of xeric challenge mode", "chambers_of_xeric_challenge_mode"),
    ],
)
def test_alias_finds_its_wom_metric(alias: str, metric: str) -> None:
    assert _alias_index()[alias] == {metric}


def test_course_alias_and_computed_metric_have_no_row() -> None:
    names = {n.metric for n in wom_metric_names(WOM_ENUM, WOM_NAMES)}

    assert ("ardy rooftop" not in _alias_index(), "ehp" in names) == (True, False)


def test_wom_display_name_is_kept() -> None:
    names = {n.metric: n.display_name for n in wom_metric_names(WOM_ENUM, WOM_NAMES)}

    assert names["calvarion"] == "Calvar'ion"

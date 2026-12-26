from __future__ import annotations

from typing import Any

import pytest
from httpx2 import AsyncClient

from app.services.goal_carry import with_carried_goals
from app.services.member_goals import public_goals, with_tracked_numbers

_SNAPSHOT = {
    "skills": {"slayer": 13_034_431.0},
    "bosses": {"zulrah": 1204, "nex": -1},
    "activities": {},
}


def _goal(**changes: Any) -> dict[str, Any]:
    goal: dict[str, Any] = {
        "id": "a",
        "title": "Zulrah",
        "category": "osrs",
        "current": 5,
        "target": 2000,
        "unit": "kc",
        "year": 2026,
        "wmMetricType": "boss_kc",
        "wmMetric": "zulrah",
    }
    return {**goal, **changes}


@pytest.mark.parametrize(
    ("changes", "current"),
    [
        ({}, 1204),
        ({"wmMetricType": "skill_xp", "wmMetric": "slayer"}, 13_034_431),
        ({"wmMetric": "nex"}, 0),
        ({"wmMetric": "yama"}, 5),
        ({"wmMetricType": None, "wmMetric": None}, 5),
        ({"year": 2025}, 5),
        ({"year": 2027}, 1204),
    ],
)
def test_tracked_goal_reads_the_snapshot(changes: dict[str, Any], current: int) -> None:
    [goal] = with_tracked_numbers([_goal(**changes)], _SNAPSHOT, 2026)
    assert goal["current"] == current


def test_public_goals_leave_out_malformed_ones() -> None:
    shown = public_goals("Ada", [_goal(year=1), _goal(id="b")])
    assert [goal.id for goal in shown] == ["b"]


def _text_goal(**changes: Any) -> dict[str, Any]:
    return _goal(type="checkbox", title="Quest cape", wmMetric=None, **changes)


@pytest.mark.parametrize(
    ("goal", "is_carried"),
    [
        (_goal(current=0), True),
        (_goal(current=1999), True),
        (_goal(current=2000), False),
        (_text_goal(checked=False), True),
        (_text_goal(checked=True), False),
        (_goal(year=2025), False),
    ],
)
def test_unfinished_goals_carry(goal: dict[str, Any], is_carried: bool) -> None:
    [kept, *carried] = with_carried_goals([goal], 2027)
    assert kept == goal
    assert len(carried) == is_carried
    for copy in carried:
        assert copy["id"] != goal["id"]
        assert copy == {**goal, "id": copy["id"], "year": 2027}


@pytest.mark.parametrize(
    "planned", [{"title": "Snakes"}, {"title": " zulrah ", "wmMetric": None}]
)
def test_planned_goal_wins_over_carried(planned: dict[str, Any]) -> None:
    goals = [_goal(), _goal(id="b", year=2027, target=3000, **planned)]
    assert with_carried_goals(goals, 2027) == goals


async def test_save_refuses_a_malformed_goal(auth_client: AsyncClient) -> None:
    resp = await auth_client.put(
        "/members/me/goals/Ada", json={"goals": [_goal(category="other")]}
    )
    assert resp.status_code == 422

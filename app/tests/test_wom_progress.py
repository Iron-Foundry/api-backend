"""A WOM participant's progress comes from the delta WOM ranks the competition by."""

from __future__ import annotations

from typing import Any

import pytest

from app.services.http.wom_progress import ranked_gained, ranked_levels, ranked_values


def _delta(metric: str, gained: int) -> dict[str, Any]:
    return {
        "metric": metric,
        "values": {"gained": gained},
        "levels": {"gained": gained // 10},
    }


@pytest.mark.parametrize(
    ("deltas", "gained"),
    [
        ([_delta("chambers_of_xeric", 10)], 10),
        ([_delta("vorkath", 12), _delta("sailing", 300), _delta("total", 312)], 312),
        ([], 0),
    ],
    ids=["one-metric", "several-metrics-total", "no-deltas"],
)
def test_progress_reads_the_ranking_delta(deltas: list[Any], gained: int) -> None:
    participation = {"deltas": deltas}

    assert ranked_gained(participation) == gained
    assert ranked_values(participation).get("gained", 0) == gained
    assert ranked_levels(participation).get("gained", 0) == gained // 10

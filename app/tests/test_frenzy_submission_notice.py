"""The game chat lines for a frenzy submission and its review, fitted to the ClanSocket limit."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest

from app.db.models import FrenzySubmission
from app.routers.frenzy._submission_notice import LINE_CHARS, fit_line, game_message

HEAD = {"item_name": "Vorkath's head", "source_name": "Vorkath"}


def _sub(
    status: str, kind: str = "item", note: str | None = None, **payload: Any
) -> FrenzySubmission:
    return FrenzySubmission(
        status=status,
        submission_type=kind,
        review_notes=note,
        player_rsn="Iron Ada",
        payload=payload,
    )


@pytest.mark.parametrize(
    ("sub", "review", "line"),
    [
        (
            _sub("approved", **HEAD, loot_source="Vorkath"),
            False,
            "Frenzy: Iron Ada - Submission for Vorkath's head from Vorkath auto accepted",
        ),
        (
            _sub("pending", **HEAD, loot_source=None),
            False,
            "Frenzy: Submission for Vorkath's head from Vorkath held for manual review by staff",
        ),
        (
            _sub("pending", "activity", name="Wintertodt", value=85),
            False,
            "Frenzy: Submission for Wintertodt: 85 held for manual review by staff",
        ),
        (
            _sub("approved", **HEAD),
            True,
            "Frenzy: Iron Ada - Submission for Vorkath's head from Vorkath approved by staff",
        ),
        (
            _sub("rejected", note="No kill count.", **HEAD),
            True,
            "Frenzy: Submission for Vorkath's head from Vorkath rejected by staff: No kill count.",
        ),
    ],
)
def test_line_names_claim_and_outcome(
    sub: FrenzySubmission, review: bool, line: str
) -> None:
    assert game_message(sub, review) == line


def _pair(p: Sequence[str]) -> str:
    return f"[{p[0]}|{p[1]}]"


@pytest.mark.parametrize(
    ("parts", "limit", "line"),
    [
        (["ab", "cd"], 7, "[ab|cd]"),
        (["ab", "cdefghij"], 10, "[ab|cd...]"),
        (["abcdefgh", "ijklmnop"], 13, "[ab...|ij...]"),
        (["éééééé", "x"], 8, "[é...|x]"),
    ],
)
def test_long_parts_are_cut_to_fit(parts: list[str], limit: int, line: str) -> None:
    fitted = fit_line(_pair, parts, limit)

    assert fitted == line
    assert len(fitted) <= limit


def test_long_note_fits_the_line_limit() -> None:
    line = game_message(_sub("rejected", note="x" * 1000, **HEAD), True)

    assert len(line) == LINE_CHARS
    assert line.startswith(
        "Frenzy: Submission for Vorkath's head from Vorkath rejected by staff: x"
    )
    assert line.endswith("x...")


def test_long_names_keep_the_outcome_words() -> None:
    sub = _sub("approved", item_name="Item " * 60, source_name="Source " * 60)

    line = game_message(sub, False)

    assert len(line) <= LINE_CHARS
    assert line.startswith("Frenzy: Iron Ada - Submission for Item ")
    assert line.endswith("... auto accepted")

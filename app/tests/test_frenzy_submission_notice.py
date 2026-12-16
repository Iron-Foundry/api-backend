"""The game chat lines for a frenzy submission and its review, fitted to the ClanSocket limit."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest

from app.db.models import FrenzySubmission
from app.routers.frenzy._submission_notice import LINE_CHARS, fit_line, game_message

HEAD = {"item_name": "Vorkath's head", "source_name": "Vorkath"}
SENDER = "<col=c95f00>Frenzy:</col>"
ACCEPTED = "<col=2f8f37>auto accepted</col>"
APPROVED = "<col=2f8f37>approved by staff</col>"
HELD = "<col=a86a00>held for manual review by staff</col>"
REJECTED = "<col=c81e1e>rejected by staff:</col>"
WHO = "Iron Ada (<col=2f8f37>Anvil</col>) -"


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
            f"{SENDER} {WHO} Submission for Vorkath's head from Vorkath {ACCEPTED}",
        ),
        (
            _sub("pending", **HEAD, loot_source=None),
            False,
            f"{SENDER} Submission for Vorkath's head from Vorkath {HELD}",
        ),
        (
            _sub("pending", "activity", name="Wintertodt", value=85),
            False,
            f"{SENDER} Submission for Wintertodt: 85 {HELD}",
        ),
        (
            _sub("approved", **HEAD),
            True,
            f"{SENDER} {WHO} Submission for Vorkath's head from Vorkath {APPROVED}",
        ),
        (
            _sub("rejected", note="No kill count.", **HEAD),
            True,
            f"{SENDER} Submission for Vorkath's head from Vorkath {REJECTED} No kill count.",
        ),
    ],
)
def test_line_names_claim_and_outcome(
    sub: FrenzySubmission, review: bool, line: str
) -> None:
    assert game_message(sub, review, "Anvil") == line


@pytest.mark.parametrize(
    ("points", "gain"),
    [
        (99, "<col=ffffff>+99 points</col>"),
        (100, "<col=5dade2>+100 points</col>"),
        (999, "<col=5dade2>+999 points</col>"),
        (1000, "<col=c95f00>+1,000 points</col>"),
        (4999, "<col=c95f00>+4,999 points</col>"),
        (5000, "<col=8b0000>+5,000 points</col>"),
    ],
)
def test_point_gain_coloured_by_size(points: int, gain: str) -> None:
    sub = _sub("approved", **HEAD, loot_source="Vorkath")

    line = game_message(sub, False, "Anvil", points=points)

    assert line == (
        f"{SENDER} {WHO} Submission for Vorkath's head from Vorkath {ACCEPTED} ({gain})"
    )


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
    line = game_message(_sub("rejected", note="x" * 1000, **HEAD), True, "Anvil")

    assert len(line) == LINE_CHARS
    assert line.startswith(
        f"{SENDER} Submission for Vorkath's head from Vorkath {REJECTED} x"
    )
    assert line.endswith("x...")


def test_player_text_carries_no_game_tags() -> None:
    sub = _sub(
        "rejected", note="<col=ff0000>x</col>", **HEAD, loot_source="<img=1>Vorkath"
    )
    sub.player_rsn = "<img=0>Iron Ada"

    line = game_message(sub, True, "Anvil")

    assert line == (
        f"{SENDER} Submission for Vorkath's head from img=1Vorkath {REJECTED} "
        "col=ff0000x/col"
    )


def test_long_names_keep_tags_and_outcome_whole() -> None:
    sub = _sub("approved", item_name="Item " * 60, source_name="Source " * 60)

    line = game_message(sub, False, "Anvil")

    assert len(line) <= LINE_CHARS
    assert line.startswith(f"{SENDER} {WHO} Submission for Item ")
    assert line.endswith(f"... {ACCEPTED}")

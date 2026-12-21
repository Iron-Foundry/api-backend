"""Each player's share of a team's points, in the order the drops came in."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.db.models import FrenzySubmission, FrenzyTemplate

from ._player_fold import PlayerFold
from ._wom_shares import tracked_names, wom_shares


def obtained_order(subs: Sequence[FrenzySubmission]) -> list[FrenzySubmission]:
    """The submissions by the time each drop came in, the first stored on a tie.

    `submitted_at` is the ClanSocket frame time, or the time of a web or staff
    submission.
    """
    return sorted(subs, key=lambda sub: (sub.submitted_at, sub.id))


def gains(before: Mapping[str, float], after: Mapping[str, float]) -> dict[str, float]:
    """Each player's change between two totals, without the players who did not move."""
    moved = {rsn: pts - before.get(rsn, 0.0) for rsn, pts in after.items()}
    return {rsn: pts for rsn, pts in moved.items() if abs(pts) > 1e-9}


def player_steps(
    template: FrenzyTemplate,
    subs: Sequence[FrenzySubmission],
    skip: frozenset[str] = frozenset(),
) -> list[dict[str, float]]:
    """Each submission's points change per player, in the order the drops came in."""
    fold = PlayerFold()
    before: dict[str, float] = {}
    steps: list[dict[str, float]] = []
    for sub in obtained_order(subs):
        fold.add(template, sub)
        after = fold.player_totals(template, skip)
        steps.append(gains(before, after))
        before = after
    return steps


def with_wom_shares(
    template: FrenzyTemplate, totals: Mapping[str, float], wom: Mapping[str, Any]
) -> dict[str, float]:
    """The submission shares plus each player's share of the Wise Old Man entries."""
    merged = dict(totals)
    for rsn, pts in wom_shares(template, wom).items():
        merged[rsn] = merged.get(rsn, 0.0) + pts
    return merged


def player_points(
    template: FrenzyTemplate,
    subs: Sequence[FrenzySubmission],
    wom: Mapping[str, Any],
) -> dict[str, float]:
    """Each player's share of the team's points; the shares add up to its total."""
    fold = PlayerFold()
    for sub in obtained_order(subs):
        fold.add(template, sub)
    totals = fold.player_totals(template, tracked_names(wom))
    return with_wom_shares(template, totals, wom)

"""The clan game lines for a team that finishes a multiplier or a Frenzy card, or climbs.

A team climbs past another team when its own points rise, the other team had
points, the team had no more points than the other team before, and has more now.
"""

from __future__ import annotations

from collections.abc import Sequence

from ._progress_marks import EventMarks, TeamMarks
from ._submission_notice import SENDER, fit_line, untagged

_EMPTY: TeamMarks = {"points": 0, "multipliers": [], "frenzy": []}


def multiplier_line(team: str, multiplier: str) -> str:
    return fit_line(
        lambda p: f"{SENDER} {p[0]} finished the {p[1]} multiplier",
        [untagged(team), untagged(multiplier)],
    )


def frenzy_line(team: str, tier: str, card: str) -> str:
    return fit_line(
        lambda p: f"{SENDER} {p[0]} finished Frenzy on {p[1]} ({p[2]})",
        [untagged(team), untagged(card), untagged(tier)],
    )


def _listed(names: Sequence[str]) -> str:
    if len(names) == 1:
        return names[0]
    return f"{', '.join(names[:-1])} and {names[-1]}"


def climb_line(team: str, passed: Sequence[str], rank: int) -> str:
    return fit_line(
        lambda p: f"{SENDER} {p[0]} passed {p[1]} and are now #{rank}",
        [untagged(team), untagged(_listed(passed))],
    )


def board_order(marks: EventMarks) -> list[str]:
    """Team ids, most points first, ties in board order like the standings."""
    return sorted(marks, key=lambda team_id: marks[team_id]["points"], reverse=True)


def passed_teams(
    team_id: str, previous: EventMarks, current: EventMarks, order: Sequence[str]
) -> list[str]:
    before = previous.get(team_id, _EMPTY)["points"]
    now = current[team_id]["points"]
    if now <= before:
        return []
    return [
        other
        for other in order
        if other != team_id
        and other in previous
        and before <= previous[other]["points"]
        and previous[other]["points"] > 0
        and current[other]["points"] < now
    ]


def _finish_lines(before: TeamMarks, now: TeamMarks) -> list[str]:
    multipliers = sorted(set(now["multipliers"]) - set(before["multipliers"]))
    held = {tuple(card) for card in before["frenzy"]}
    cards = [card for card in now["frenzy"] if tuple(card) not in held]
    return [multiplier_line(now["name"], m) for m in multipliers] + [
        frenzy_line(now["name"], tier, card) for tier, card in cards
    ]


def progress_lines(previous: EventMarks, current: EventMarks) -> list[str]:
    """The finish lines of each team in board order, then the climb lines."""
    lines: list[str] = []
    for team_id, now in current.items():
        lines += _finish_lines(previous.get(team_id, _EMPTY), now)
    order = board_order(current)
    for rank, team_id in enumerate(order, start=1):
        passed = passed_teams(team_id, previous, current, order)
        if passed:
            names = [current[other]["name"] for other in passed]
            lines.append(climb_line(current[team_id]["name"], names, rank))
    return lines

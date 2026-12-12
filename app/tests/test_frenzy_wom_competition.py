"""The frenzy WOM competition: its start time, and our teams as WOM sees them."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.db.models import FrenzySignup, FrenzyTeam
from app.routers.frenzy._wom_roster import desired_teams, link_players, teams_match
from app.routers.frenzy.wom_competition import competition_start

NOW = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("starts_at", "start"),
    [
        (None, NOW + timedelta(minutes=1)),
        (NOW - timedelta(days=1), NOW + timedelta(minutes=1)),
        (NOW + timedelta(days=2), NOW + timedelta(days=2)),
    ],
    ids=["no-start", "start-in-past", "start-in-future"],
)
def test_competition_never_starts_in_the_past(
    starts_at: datetime | None, start: datetime
) -> None:
    assert competition_start(starts_at, NOW) == start


def _pair(
    rsn: str, team: str, player_id: int | None = None
) -> tuple[FrenzySignup, FrenzyTeam]:
    return FrenzySignup(rsn=rsn, wom_player_id=player_id), FrenzyTeam(name=team)


def test_renamed_player_keeps_team_place() -> None:
    pairs = [_pair("Iron Ada", "Anvil"), _pair("Saltwater", "Anvil", 9)]
    details = {
        "type": "team",
        "participations": [
            {"teamName": "Anvil", "player": {"id": 4, "username": "iron ada"}},
            {"teamName": "Anvil", "player": {"id": 9, "username": "salt renamed"}},
        ],
    }

    link_players([s for s, _ in pairs], details)
    teams = desired_teams(pairs, {4: "iron ada", 9: "salt renamed"})

    assert pairs[0][0].wom_player_id == 4
    assert teams == [{"name": "Anvil", "participants": ["iron ada", "salt renamed"]}]
    assert teams_match(teams, details)
    assert not teams_match([{"name": "Anvil", "participants": ["iron ada"]}], details)

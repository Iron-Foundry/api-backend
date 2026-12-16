"""The log line for a frenzy team member's ClanSocket loot frame."""

from __future__ import annotations

import pytest
from osrsclans.models.loot_event import LootEvent

from app.routers.frenzy._clansocket_submissions import TeamSignup, loot_line
from app.tests._clansocket_shapes import loot_frame

SIGNUP = TeamSignup(
    event_id=2,
    team_id=6,
    discord_user_id=900_001,
    rsn="LD Salt",
    tiers={},
    trusted_sources=["clansocket"],
    starts_at=None,
    ends_at=None,
)


def _loot(source: str | None) -> LootEvent:
    data = loot_frame("Barrows", [(4710, "Ahrim's staff", 1), (560, "Death rune", 90)])
    return LootEvent.from_dict({**data["data"], "source": source})


@pytest.mark.parametrize(
    ("source", "made", "in_window", "tail"),
    [
        ("Barrows", 1, True, "at Barrows in event 2: {items} -> submissions: 1"),
        ("Barrows", 0, False, "at Barrows in event 2: {items} -> outside the window"),
        (None, 0, True, "at no source in event 2: {items} -> submissions: 0"),
    ],
    ids=["scored", "outside-window", "no-source"],
)
def test_loot_line_names_drop_and_outcome(
    source: str | None, made: int, in_window: bool, tail: str
) -> None:
    line = loot_line(SIGNUP, _loot(source), "evt-loot-1", made, in_window)

    items = "Ahrim's staff x1, Death rune x90"
    assert line == f"ClanSocket loot evt-loot-1 from LD Salt {tail.format(items=items)}"

from __future__ import annotations

import pytest

from app.services.parser import parse_pk


@pytest.mark.parametrize(
    ("message", "member", "death", "gp"),
    [
        (
            "Barrows Bob has defeated Pk Andy and received (1,284,500 coins) worth of loot!",
            "Barrows Bob",
            False,
            1284500,
        ),
        (
            "Iron Ada has been defeated by Pk Andy in The Wilderness.",
            "Iron Ada",
            True,
            None,
        ),
        (
            "Iron Ada has been defeated by Pk Andy in The Wilderness"
            " and lost (52,000 coins) worth of loot.",
            "Iron Ada",
            True,
            52000,
        ),
    ],
)
def test_pk_names_the_clan_member(
    message: str, member: str, death: bool, gp: int | None
) -> None:
    parsed = parse_pk(message)
    assert parsed is not None
    assert (parsed.member, parsed.death, parsed.gp_exchanged) == (member, death, gp)

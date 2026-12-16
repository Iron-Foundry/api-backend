from __future__ import annotations

import pytest

from app.services.discord_game_lines import discord_line, spacebar_notice


def test_member_text_cannot_open_a_game_tag() -> None:
    assert discord_line("Iron Ada", "<col=ff0000>hi</col> <3") == (
        "[<col=5865f2>Discord</col>] Iron Ada: <lt>col=ff0000<gt>hi<lt>/col<gt> <lt>3"
    )


@pytest.mark.parametrize(
    ("before", "count", "notice"),
    [
        (0, 1, None),
        (1, 2, "Spacebar check started!"),
        (2, 3, "Spacebar check: 3"),
        (3, 0, "Spacebar check failed at 3!"),
        (1, 0, None),
    ],
)
def test_spacebar_notice_follows_the_run(
    before: int, count: int, notice: str | None
) -> None:
    assert spacebar_notice(before, count) == notice

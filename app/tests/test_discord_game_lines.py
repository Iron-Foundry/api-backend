from __future__ import annotations

import pytest

from app.services.discord_game_lines import discord_line, spacebar_notice


def test_member_text_cannot_open_a_game_tag() -> None:
    assert discord_line("Iron Ada", "<col=ff0000>hi</col> <3") == (
        "[<col=0000ff>Discord</col>] Iron Ada: <lt>col=ff0000<gt>hi<lt>/col<gt> <lt>3"
    )


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        (
            "see https://www.Example.com/a?b=1.",
            "see <col=0000ff><u>www.example.com #chatscape</u></col>.",
        ),
        (
            "HTTP://wiki.osrs.com:443/<x> <3",
            "<col=0000ff><u>wiki.osrs.com #chatscape</u></col> <lt>3",
        ),
        ("ftp://x.com and https://localhost", "ftp://x.com and https://localhost"),
    ],
    ids=["https", "http-escaped", "not-a-web-link"],
)
def test_links_show_as_their_domain(text: str, shown: str) -> None:
    assert discord_line("Iron Ada", text) == (
        f"[<col=0000ff>Discord</col>] Iron Ada: {shown}"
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

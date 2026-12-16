from __future__ import annotations

import pytest

from app.routers.clansocket._chat import is_presence_notice


@pytest.mark.parametrize(
    ("text", "notice"),
    [
        ("gicke has left.", True),
        ("Old Schmon has joined.", True),
        ("gicke has left the clan.", False),
        ("Iron Ada has joined the clan.", False),
        ("Iron Ada received a drop: Dragon warhammer (21,400,000 coins).", False),
    ],
)
def test_login_notice_is_not_a_clan_broadcast(text: str, notice: bool) -> None:
    assert is_presence_notice(text) is notice

from __future__ import annotations

import pytest

from app.services.dispatcher import content_key

PLAIN = "Iron Ada received a drop: Dragon warhammer (21,400,000 coins)."


@pytest.mark.parametrize(
    ("trackscape", "clansocket", "same"),
    [
        (f"<img=22> {PLAIN}", PLAIN, True),
        (
            "Iron Ada received a drop: <col=ef1020>Dragon warhammer</col>"
            " (21,400,000 coins).",
            PLAIN,
            True,
        ),
        (
            "CA_ID:237|Iron Ada has completed an elite combat task: Veteran. <img=41>",
            "Iron Ada has completed an elite combat task: Veteran.",
            True,
        ),
        (PLAIN, PLAIN.replace("warhammer", "pickaxe"), False),
    ],
    ids=["image-tag", "colour-tag", "ca-id-prefix", "other-text"],
)
def test_content_key_ignores_game_tags(
    trackscape: str, clansocket: str, same: bool
) -> None:
    keys = (
        content_key("Iron\xa0Foundry", trackscape),
        content_key("iron foundry", clansocket),
    )

    assert (keys[0] == keys[1]) is same

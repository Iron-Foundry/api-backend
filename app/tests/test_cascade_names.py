from __future__ import annotations

import pytest

from app.services.rsn_cascade.cascade import names_to_cascade


@pytest.mark.parametrize(
    ("history", "held", "names"),
    [
        ([], {"ada alt"}, ["Iron Ada"]),
        (["Old Ada", "Iron Ada"], set(), ["Iron Ada", "Old Ada"]),
        (["Ada"], set(), ["Iron Ada"]),
        (["Taken Name"], {"taken name"}, ["Iron Ada"]),
    ],
    ids=["alt-kept", "earlier-names", "new-name-skipped", "held-history-skipped"],
)
def test_cascade_covers_only_the_account(
    history: list[str], held: set[str], names: list[str]
) -> None:
    assert names_to_cascade("Iron Ada", history, "Ada", held) == names

from __future__ import annotations

import pytest

from app.services.rsn_cascade.account_rename import merged_history


@pytest.mark.parametrize(
    ("kept", "dropped", "dropped_rsn", "merged"),
    [
        (
            ["Jaakeee", "Iron Jaakeee"],
            ["Iron Jaakeee"],
            "Jaakeee",
            ["Jaakeee", "Iron Jaakeee"],
        ),
        ([], ["Iron Ada"], "Ada", ["Iron Ada", "Ada"]),
        (["iron ada"], ["Iron Ada"], "Ada", ["iron ada", "Ada"]),
    ],
    ids=["already-held", "empty-kept", "any-case"],
)
def test_merged_history_adds_missing_names_once(
    kept: list[str], dropped: list[str], dropped_rsn: str, merged: list[str]
) -> None:
    assert merged_history(kept, dropped, dropped_rsn) == merged

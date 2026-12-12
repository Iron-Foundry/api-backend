"""Our WOM competition calls use `metrics`, never the deprecated single `metric`."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from app.services.competitions import (
    CreateCompetitionInput,
    EditCompetitionInput,
    create_competition,
    edit_competition,
)
from app.services.http import WiseOldManHandler
from app.services.http.wom_competition import competition_metric

NOW = datetime(2026, 12, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    ("competition", "metric"),
    [
        ({"metrics": [{"metric": "smithing"}, {"metric": "mining"}]}, "smithing"),
        ({"metrics": []}, ""),
        ({"metric": "smithing"}, ""),
    ],
    ids=["first-of-several", "none", "deprecated-field-ignored"],
)
def test_competition_metric_reads_metrics(
    competition: dict[str, Any], metric: str
) -> None:
    assert competition_metric(competition) == metric


async def test_create_and_edit_send_metrics() -> None:
    create = AsyncMock(return_value={})
    edit = AsyncMock(return_value={})
    data = CreateCompetitionInput(
        title="SOTW", metric="smithing", starts_at=NOW, ends_at=NOW + timedelta(days=7)
    )

    with (
        patch.object(WiseOldManHandler, "create_competition", create),
        patch.object(WiseOldManHandler, "edit_competition", edit),
    ):
        await create_competition(data, group_id=1, group_key="key")
        await edit_competition(
            1, EditCompetitionInput(metric="mining"), group_key="key"
        )

    created: dict[str, Any] = create.await_args.args[0] if create.await_args else {}
    edited: dict[str, Any] = edit.await_args.args[1] if edit.await_args else {}
    assert (created.get("metrics"), "metric" in created) == (["smithing"], False)
    assert (edited.get("metrics"), "metric" in edited) == (["mining"], False)

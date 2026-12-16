from __future__ import annotations

from typing import Any

from app.db.models import FrenzyTeam, FrenzyTemplate

from ._progress import _item_key
from ._scoring import _compute_scores_from_progress, _compute_team_scores


def item_gain(
    template: FrenzyTemplate, team: FrenzyTeam, payload: dict[str, Any]
) -> int:
    """The team's points with an approved item minus its points without that item.

    `team.item_progress` already holds the item. The gain counts the Frenzy bonus
    and any multiplier the item completes.
    """
    progress = team.item_progress or {}
    key = _item_key(payload)
    held = int(progress.get(key, 0))
    without = {**progress, key: max(0, held - int(payload.get("quantity", 1)))}
    before = _compute_scores_from_progress(
        template,
        without,
        team.activity_progress or {},
        team.milestone_progress or {},
    )
    return _compute_team_scores(template, team)["total"] - before["total"]

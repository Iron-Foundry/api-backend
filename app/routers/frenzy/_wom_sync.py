"""Frenzy progress from the event's linked Wise Old Man competition, one details call per sync."""

from __future__ import annotations

from typing import Any

import httpx2
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzyTeam, FrenzyTemplate
from app.services.http import WiseOldManHandler

from ._progress import _recompute_team_progress
from ._wom_gains import team_metric_gains, wom_progress
from ._wom_metrics import known_metrics, tracked_entries
from ._wom_roster import (
    desired_teams,
    link_players,
    load_roster,
    roster_key,
    teams_match,
    wom_usernames,
)


class WomKeyMissingError(Exception):
    """The competition needs a change (metrics or teams), and no group key can make it."""


def _held_metrics(details: dict[str, Any]) -> list[str]:
    return [m["metric"] for m in details.get("metrics", []) if isinstance(m, dict)]


def needed_metrics(event: FrenzyEvent, template: FrenzyTemplate) -> set[str]:
    """The WOM metrics the tracked activities, milestones and leaderboards read."""
    tracked = {m for metrics in tracked_entries(template).values() for m in metrics}
    return tracked | known_metrics(event.leaderboard_metrics or [])


async def competition_details(
    wom: WiseOldManHandler, comp_id: int, needed: set[str], group_key: str | None
) -> dict[str, Any]:
    """The competition's details, after any needed metric it lacks is added.

    Raises `WomKeyMissingError` when metrics are missing and `group_key` is unset.
    """
    details = await wom.get_competition_details(comp_id)
    held = _held_metrics(details)
    missing = sorted(needed - set(held))
    if not missing:
        return details
    if not group_key:
        raise WomKeyMissingError(f"The competition lacks {', '.join(missing)}.")
    logger.info("frenzy wom sync: adding {} to competition {}", missing, comp_id)
    payload = {"metrics": held + missing, "verificationCode": group_key}
    if not await _is_edited(wom, comp_id, payload):
        return details
    return await wom.get_competition_details(comp_id)


async def _is_edited(
    wom: WiseOldManHandler, comp_id: int, payload: dict[str, Any]
) -> bool:
    # The progress read does not depend on the edit, so a refused edit is logged
    # with WOM's reply and the sync goes on with what the competition holds.
    try:
        await wom.edit_competition(comp_id, payload)
    except httpx2.HTTPStatusError as exc:
        logger.warning(
            "frenzy wom sync: WOM refused the edit of competition {} ({}): {}",
            comp_id,
            exc.response.status_code,
            exc.response.text[:500],
        )
        return False
    return True


async def push_teams(
    session: AsyncSession,
    event: FrenzyEvent,
    wom: WiseOldManHandler,
    details: dict[str, Any],
    group_key: str | None,
) -> dict[str, Any]:
    """Link the roster to WOM players, then give WOM our teams when its own differ.

    Returns the details WOM holds afterwards. A classic competition has no teams to set.
    """
    pairs = await load_roster(session, event.id)
    link_players([s for s, _ in pairs], details)
    if details.get("type") != "team" or event.wom_comp_id is None:
        return details
    desired = desired_teams(pairs, wom_usernames(details))
    if teams_match(desired, details):
        return details
    if not group_key:
        raise WomKeyMissingError("The competition's teams differ and no key is set.")
    logger.info("frenzy wom sync: updating teams of competition {}", event.wom_comp_id)
    payload = {"teams": desired, "verificationCode": group_key}
    if not await _is_edited(wom, event.wom_comp_id, payload):
        return details
    details = await wom.get_competition_details(event.wom_comp_id)
    link_players([s for s, _ in pairs], details)
    return details


async def apply_wom_progress(
    session: AsyncSession,
    event: FrenzyEvent,
    template: FrenzyTemplate,
    details: dict[str, Any],
) -> int:
    """Store each team's tracked progress from `details`; returns the teams updated."""
    roster: dict[int, set[str]] = {}
    for signup, team in await load_roster(session, event.id):
        roster.setdefault(team.id, set()).add(roster_key(signup))
    tracked = tracked_entries(template)
    gains = team_metric_gains(details, roster)
    teams = await session.execute(
        select(FrenzyTeam).where(FrenzyTeam.event_id == event.id)
    )
    count = 0
    for team in teams.scalars():
        team.wom_progress = wom_progress(tracked, gains.get(team.id, {}))
        await _recompute_team_progress(session, team)
        count += 1
    return count


async def sync_event_progress(
    session: AsyncSession,
    event: FrenzyEvent,
    wom: WiseOldManHandler,
    group_key: str | None,
) -> int:
    """Read the linked competition, keep its metrics and teams ours, store the progress."""
    template = await session.get(FrenzyTemplate, event.template_id)
    if template is None or event.wom_comp_id is None:
        return 0
    needed = needed_metrics(event, template)
    details = await competition_details(wom, event.wom_comp_id, needed, group_key)
    details = await push_teams(session, event, wom, details, group_key)
    return await apply_wom_progress(session, event, template, details)

"""A frenzy team's plan: check an entry against the card, read the plan, replace the list."""

from __future__ import annotations

from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import and_, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    FrenzyEvent,
    FrenzySignup,
    FrenzySourceFlag,
    FrenzyTeam,
    FrenzyTeamPriority,
    FrenzyTemplate,
)

from ._submission_card import plan_entry_problem
from .team_plan_schemas import PriorityEntry, SourceFlagOut, TeamPlanOut


async def _template(session: AsyncSession, team: FrenzyTeam) -> FrenzyTemplate:
    event = await session.get(FrenzyEvent, team.event_id)
    template = await session.get(FrenzyTemplate, event.template_id) if event else None
    if template is None:
        raise HTTPException(409, "The event has no card.")
    return template


async def check_on_card(
    session: AsyncSession, team: FrenzyTeam, entries: list[PriorityEntry]
) -> None:
    """422 when an entry is not on the card of the team's event."""
    template = await _template(session, team)
    for entry in entries:
        problem = plan_entry_problem(
            template, entry.tier, entry.source_name, entry.item_name
        )
        if problem is not None:
            raise HTTPException(422, f"{entry.source_name}: {problem}")


def _check_no_repeats(entries: list[PriorityEntry]) -> None:
    keys = [(e.tier, e.source_name, e.item_name) for e in entries]
    if len(set(keys)) != len(keys):
        raise HTTPException(422, "The priority list names one entry more than once.")


async def read_plan(
    session: AsyncSession, team: FrenzyTeam, user_id: int, can_edit: bool
) -> TeamPlanOut:
    """The team's priorities in order, and its flags with each flagger's RSN."""
    priorities = await session.execute(
        select(FrenzyTeamPriority)
        .where(FrenzyTeamPriority.team_id == team.id)
        .order_by(FrenzyTeamPriority.position)
    )
    flags = await session.execute(
        select(FrenzySourceFlag, FrenzySignup.rsn)
        .join(
            FrenzySignup,
            and_(
                FrenzySignup.event_id == team.event_id,
                FrenzySignup.discord_user_id == FrenzySourceFlag.discord_user_id,
            ),
        )
        .where(FrenzySourceFlag.team_id == team.id)
        .order_by(FrenzySourceFlag.flagged_at)
    )
    return TeamPlanOut(
        priorities=[
            PriorityEntry(tier=p.tier, source_name=p.source_name, item_name=p.item_name)
            for p in priorities.scalars()
        ],
        flags=[
            SourceFlagOut(
                tier=f.tier,
                source_name=f.source_name,
                rsn=rsn,
                is_mine=f.discord_user_id == user_id,
                flagged_at=f.flagged_at,
            )
            for f, rsn in flags.tuples()
        ],
        can_edit_priorities=can_edit,
    )


async def replace_priorities(
    session: AsyncSession,
    team: FrenzyTeam,
    entries: list[PriorityEntry],
    user_id: int,
    now: datetime,
) -> None:
    """Store `entries` as the team's whole priority list, in their order.

    422 when an entry is not on the event's card or appears twice.
    """
    _check_no_repeats(entries)
    await check_on_card(session, team, entries)
    await session.execute(
        delete(FrenzyTeamPriority).where(FrenzyTeamPriority.team_id == team.id)
    )
    session.add_all(
        FrenzyTeamPriority(
            team_id=team.id,
            position=position,
            tier=entry.tier,
            source_name=entry.source_name,
            item_name=entry.item_name,
            updated_by=user_id,
            updated_at=now,
        )
        for position, entry in enumerate(entries)
    )

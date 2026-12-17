from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    FrenzyEvent,
    FrenzySubmission,
    FrenzyTeam,
    FrenzyTemplate,
    FrenzyTemplateVersion,
    User,
)

from ._template_renames import card_renames, renamed_payload, renamed_progress


async def load_template(session: AsyncSession, template_id: int) -> FrenzyTemplate:
    """Return the template, or raise 404 when it does not exist."""
    tmpl = (
        await session.execute(
            select(FrenzyTemplate).where(FrenzyTemplate.id == template_id)
        )
    ).scalar_one_or_none()
    if tmpl is None:
        raise HTTPException(404, "Template not found.")
    return tmpl


async def next_version_number(session: AsyncSession, template_id: int) -> int:
    """Return the version number the template's next snapshot takes."""
    max_ver = (
        await session.execute(
            select(func.max(FrenzyTemplateVersion.version_number)).where(
                FrenzyTemplateVersion.template_id == template_id
            )
        )
    ).scalar_one_or_none()
    return (max_ver or 0) + 1


def snapshot(
    tmpl: FrenzyTemplate, version_number: int, uid: int, now: datetime
) -> FrenzyTemplateVersion:
    """Return a version row that holds the template's current definition."""
    return FrenzyTemplateVersion(
        template_id=tmpl.id,
        version_number=version_number,
        tiers=tmpl.tiers,
        activities=tmpl.activities,
        milestones=tmpl.milestones,
        multipliers=tmpl.multipliers,
        section_icons=tmpl.section_icons,
        edited_by=uid,
        created_at=now,
    )


def template_out(tmpl: FrenzyTemplate) -> dict[str, Any]:
    """Return one template with its full tier and task definition."""
    return {
        "id": tmpl.id,
        "name": tmpl.name,
        "description": tmpl.description,
        "points_per_ehb": tmpl.points_per_ehb,
        "tiers": tmpl.tiers,
        "activities": tmpl.activities,
        "milestones": tmpl.milestones,
        "multipliers": tmpl.multipliers,
        "section_icons": tmpl.section_icons,
        "version_number": tmpl.version_number,
        "created_at": tmpl.created_at.isoformat(),
        "updated_at": tmpl.updated_at.isoformat(),
    }


async def carry_card_renames(
    session: AsyncSession, tmpl: FrenzyTemplate, new_tiers: dict[str, Any]
) -> None:
    """Move the drops of each card that `new_tiers` renames to the card's new name.

    It covers the submissions and the team progress of all events on the template.
    Call it before `tmpl.tiers` takes `new_tiers`.
    """
    renames = card_renames(tmpl.tiers or {}, new_tiers)
    if not renames:
        return
    event_ids = select(FrenzyEvent.id).where(FrenzyEvent.template_id == tmpl.id)
    subs = await session.scalars(
        select(FrenzySubmission).where(
            FrenzySubmission.event_id.in_(event_ids),
            FrenzySubmission.submission_type == "item",
            FrenzySubmission.payload["tier"].astext.in_({t for t, _ in renames}),
        )
    )
    for sub in subs:
        payload = renamed_payload(sub.payload or {}, renames)
        if payload is not None:
            sub.payload = payload
    teams = await session.scalars(
        select(FrenzyTeam).where(FrenzyTeam.event_id.in_(event_ids))
    )
    for team in teams:
        team.item_progress = renamed_progress(team.item_progress or {}, renames)


def editor_out(u: User | None) -> dict[str, Any] | None:
    """Return the public fields of a version's editor, or None when unknown."""
    if u is None:
        return None
    return {
        "discord_user_id": u.discord_user_id,
        "discord_username": u.discord_username,
        "rsn": u.rsn,
        "avatar": u.discord_avatar_url,
    }

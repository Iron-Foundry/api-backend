from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzyEvent, FrenzySignup, FrenzyTemplate

from ._clansocket_submissions import TeamSignup


async def team_signups(
    session: AsyncSession, rsns: set[str]
) -> dict[str, list[TeamSignup]]:
    """The drafted signups of active events under these RSNs, by lower-case RSN."""
    rows = await session.execute(
        select(FrenzySignup, FrenzyEvent, FrenzyTemplate.tiers)
        .join(FrenzyEvent, FrenzyEvent.id == FrenzySignup.event_id)
        .join(FrenzyTemplate, FrenzyTemplate.id == FrenzyEvent.template_id)
        .where(
            FrenzyEvent.is_active.is_(True),
            FrenzySignup.team_id.is_not(None),
            func.lower(FrenzySignup.rsn).in_({rsn.lower() for rsn in rsns}),
        )
    )
    by_rsn: dict[str, list[TeamSignup]] = {}
    for signup, event, tiers in rows.tuples():
        if signup.team_id is None:
            continue
        by_rsn.setdefault(signup.rsn.lower(), []).append(
            TeamSignup(
                event_id=event.id,
                team_id=signup.team_id,
                discord_user_id=signup.discord_user_id,
                rsn=signup.rsn,
                tiers=tiers,
                trusted_sources=list(event.trusted_sources or []),
                starts_at=event.starts_at,
                ends_at=event.ends_at,
            )
        )
    return by_rsn

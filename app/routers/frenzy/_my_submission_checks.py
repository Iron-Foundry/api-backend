"""The checks a player's own submission passes: a placed signup and their own proof images."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Asset, FrenzySignup

from .signups import find_signup


async def placed_signup(
    session: AsyncSession, event_id: int, user: dict[str, Any]
) -> FrenzySignup:
    """The caller's signup for the event. It must be on a team."""
    signup = await find_signup(session, event_id, int(user["sub"]))
    if signup is None:
        raise HTTPException(403, "Sign up for the event first.")
    if signup.team_id is None:
        raise HTTPException(409, "You are not on a team yet.")
    return signup


async def own_proof_urls(
    session: AsyncSession, ids: list[UUID], user_id: int
) -> list[str]:
    """The served addresses of the proof images, each one uploaded by the player."""
    rows = await session.execute(
        select(Asset).where(Asset.id.in_(ids), Asset.uploaded_by == user_id)
    )
    assets = {a.id: a for a in rows.scalars()}
    if len(assets) != len(set(ids)):
        raise HTTPException(422, "Each proof image must be one you uploaded.")
    return [f"/assets/file/{assets[i].filename}" for i in dict.fromkeys(ids)]

"""Staff subs onto a frenzy team once the draft is complete."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import ScalarSelect, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzySignup, User, UserAccount
from app.dependencies import get_session, get_valkey
from app.services.frenzy_draft_live import publish_draft_change
from app.services.page_permissions import require_page_permission
from app.services.signup_account import signup_account

from ._discord_payload import sync_if_provisioned
from ._draft_roster import sync_participants
from ._draft_view import build_view, draft_or_404
from .draft_schemas import DraftSubBody, DraftView, SubCandidate
from .signups import find_signup

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


def _signup_rsn(event_id: int) -> ScalarSelect[str]:
    return (
        select(FrenzySignup.rsn)
        .where(
            FrenzySignup.event_id == event_id,
            FrenzySignup.discord_user_id == User.discord_user_id,
        )
        .correlate(User)
        .scalar_subquery()
    )


def _primary_rsn() -> ScalarSelect[str]:
    return (
        select(UserAccount.rsn)
        .where(UserAccount.discord_user_id == User.discord_user_id)
        .order_by(UserAccount.is_primary.desc(), UserAccount.created_at.asc())
        .limit(1)
        .correlate(User)
        .scalar_subquery()
    )


@router.get("/events/{event_id}/draft/subs/candidates")
async def list_sub_candidates(
    event_id: int,
    search: str | None = Query(default=None, max_length=64),
    limit: int = Query(default=25, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
    _perm: None = _PERM,
) -> list[SubCandidate]:
    """Members with a linked account and no team, signed-up members first.

    `rsn` is the RSN the sub joins under: the signup's, else the primary account's.
    """
    await draft_or_404(session, event_id)
    of_event = FrenzySignup.event_id == event_id
    on_team = select(FrenzySignup.discord_user_id).where(
        of_event, FrenzySignup.team_id.is_not(None)
    )
    signed = select(FrenzySignup.discord_user_id).where(of_event)
    signed_up = User.discord_user_id.in_(signed).label("signed_up")
    rsn = func.coalesce(_signup_rsn(event_id), _primary_rsn()).label("rsn")
    stmt = select(User.discord_user_id, User.discord_username, rsn, signed_up).where(
        User.discord_user_id.notin_(on_team),
        User.discord_user_id.in_(select(UserAccount.discord_user_id)),
    )
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(rsn.ilike(pattern) | User.discord_username.ilike(pattern))
    rows = await session.execute(
        stmt.order_by(signed_up.desc(), rsn.asc()).limit(limit)
    )
    return [
        SubCandidate(
            discord_user_id=str(row.discord_user_id),
            discord_username=row.discord_username,
            rsn=row.rsn,
            signed_up=row.signed_up,
        )
        for row in rows
    ]


@router.post("/events/{event_id}/draft/subs")
async def sub_in(
    event_id: int,
    body: DraftSubBody,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> DraftView:
    """Put a member onto a team, under their signup or else their primary RSN."""
    draft = await draft_or_404(session, event_id, lock=True)
    if draft.state != "complete":
        raise HTTPException(409, "Subs join after the draft is complete.")
    if body.team_id not in draft.team_ids:
        raise HTTPException(422, "That team is not part of this draft.")
    user_id = int(body.discord_user_id)
    now = datetime.now(UTC)
    signup = await find_signup(session, event_id, user_id)
    if signup is None:
        account = await signup_account(session, user_id, None)
        signup = FrenzySignup(
            event_id=event_id,
            discord_user_id=user_id,
            account_id=account.id,
            rsn=account.rsn,
            wants_captain=False,
            signed_up_at=now,
        )
        session.add(signup)
    elif signup.team_id is not None:
        raise HTTPException(409, "That member is already on a team.")
    signup.team_id = body.team_id
    signup.pick_kind = "sub"
    await session.flush()
    await sync_participants(session, event_id)
    draft.updated_at = now
    await session.commit()
    await publish_draft_change(valkey, event_id)
    await sync_if_provisioned(session, valkey, event_id)
    return await build_view(session, draft)

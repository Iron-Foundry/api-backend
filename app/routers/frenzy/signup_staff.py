"""Staff edits and drops of a frenzy event's signups, at every stage of the draft."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyDraft, FrenzySignup
from app.dependencies import get_session, get_valkey
from app.services.frenzy_draft_live import publish_draft_change
from app.services.page_permissions import require_page_permission
from app.services.signup_account import linked_accounts, signup_account

from ._draft_roster import finish_if_done, sync_participants
from .signup_schemas import FrenzySignupAccount, FrenzySignupPatch

router = APIRouter()

_PERM = Depends(require_page_permission("frenzy.admin", "edit"))


async def _signup_or_404(
    session: AsyncSession, event_id: int, signup_id: int
) -> FrenzySignup:
    signup = await session.get(FrenzySignup, signup_id)
    if signup is None or signup.event_id != event_id:
        raise HTTPException(404, "Signup not found.")
    return signup


async def _event_draft(session: AsyncSession, event_id: int) -> FrenzyDraft | None:
    return (
        await session.execute(
            select(FrenzyDraft).where(FrenzyDraft.event_id == event_id)
        )
    ).scalar_one_or_none()


def _release_captain(draft: FrenzyDraft, signup_id: int) -> None:
    if signup_id not in draft.captain_ids:
        return
    if draft.state != "setup":
        raise HTTPException(409, "A captain stays with their team.")
    draft.captain_ids = [c for c in draft.captain_ids if c != signup_id]
    draft.updated_at = datetime.now(UTC)


@router.get("/events/{event_id}/signups/{signup_id}/accounts")
async def list_signup_accounts(
    event_id: int,
    signup_id: int,
    session: AsyncSession = Depends(get_session),
    _perm: None = _PERM,
) -> list[FrenzySignupAccount]:
    """The linked RSNs of the signup's member, primary first."""
    signup = await _signup_or_404(session, event_id, signup_id)
    return [
        FrenzySignupAccount(
            id=a.id,
            rsn=a.rsn,
            is_primary=a.is_primary,
            in_use=a.id == signup.account_id,
        )
        for a in await linked_accounts(session, signup.discord_user_id)
    ]


@router.patch("/events/{event_id}/signups/{signup_id}", status_code=204)
async def edit_signup(
    event_id: int,
    signup_id: int,
    body: FrenzySignupPatch,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> Response:
    """Move a signup to another linked account of its member, or change its opt-in.

    The time zone changes too when the body names one. A drafted member's team
    lists the new RSN at once.
    """
    signup = await _signup_or_404(session, event_id, signup_id)
    if body.account_id is not None:
        account = await signup_account(session, signup.discord_user_id, body.account_id)
        signup.account_id = account.id
        signup.rsn = account.rsn
    if body.wants_captain is not None:
        signup.wants_captain = body.wants_captain
    if body.timezone is not None:
        signup.timezone = body.timezone
    if signup.team_id is not None:
        await sync_participants(session, event_id)
    await session.commit()
    if await _event_draft(session, event_id) is not None:
        await publish_draft_change(valkey, event_id)
    return Response(status_code=204)


@router.delete("/events/{event_id}/signups/{signup_id}", status_code=204)
async def drop_signup(
    event_id: int,
    signup_id: int,
    session: AsyncSession = Depends(get_session),
    valkey: Valkey = Depends(get_valkey),
    _perm: None = _PERM,
) -> Response:
    """Remove a signup from the event, and from its team when it is drafted.

    A chosen captain leaves the draft setup. After the draw a captain stays.
    """
    signup = await _signup_or_404(session, event_id, signup_id)
    draft = await _event_draft(session, event_id)
    if draft is not None:
        _release_captain(draft, signup_id)
    on_team = signup.team_id is not None
    await session.delete(signup)
    await session.flush()
    if on_team:
        await sync_participants(session, event_id)
    if draft is not None and draft.state == "picking":
        await finish_if_done(session, draft)
    await session.commit()
    if draft is not None:
        await publish_draft_change(valkey, event_id)
    return Response(status_code=204)

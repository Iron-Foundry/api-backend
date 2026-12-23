"""Open or close a survey template, and set which roles can read its responses."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import SurveyTemplate
from app.dependencies import get_current_user, get_session

from ._access import require_survey_action, template_or_404
from .management_schemas import OpenUpdate, VisibilityUpdate

router = APIRouter()


async def _set_flag(
    session: AsyncSession, template_id: str, key: str, value: object
) -> None:
    row = await template_or_404(session, template_id)
    raw = row.questions or {}
    updated = (
        {"fields": raw, key: value} if isinstance(raw, list) else {**raw, key: value}
    )
    await session.execute(
        update(SurveyTemplate)
        .where(SurveyTemplate.template_id == template_id)
        .values(questions=updated)
    )
    await session.commit()


@router.patch("/{template_id}/open")
async def set_open(
    template_id: str,
    body: OpenUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Publish or close a survey. Requires edit on Staff - Surveys."""
    await require_survey_action(current_user, session, "edit")
    await _set_flag(session, template_id, "is_open", body.is_open)
    return {"template_id": template_id, "is_open": body.is_open}


@router.patch("/{template_id}/visibility")
async def set_visibility(
    template_id: str,
    body: VisibilityUpdate,
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Set which roles can read responses; an empty list means none set. Requires edit."""
    await require_survey_action(current_user, session, "edit")
    visibility = body.visibility or None
    await _set_flag(session, template_id, "visibility", visibility)
    return {"template_id": template_id, "visibility": visibility}

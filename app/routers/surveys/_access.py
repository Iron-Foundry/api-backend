"""The permission check and the template lookup of the survey management routes."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import SurveyTemplate
from app.services.page_permissions import check_page_permission

from ._helpers import get_roles

SurveyAction = Literal["create", "edit", "delete"]


async def require_survey_action(
    current_user: dict[str, Any], session: AsyncSession, action: SurveyAction
) -> None:
    """403 unless the caller's roles hold `action` on the Staff - Surveys page."""
    roles = await get_roles(current_user, session)
    if not await check_page_permission("staff.surveys", action, roles, session):
        raise HTTPException(
            403, f"Requires the {action} permission on Staff - Surveys."
        )


async def template_or_404(session: AsyncSession, template_id: str) -> SurveyTemplate:
    row = (
        await session.execute(
            select(SurveyTemplate).where(SurveyTemplate.template_id == template_id)
        )
    ).scalar_one_or_none()
    if row is None:
        raise HTTPException(404, "Template not found.")
    return row

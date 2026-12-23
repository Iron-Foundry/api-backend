"""Delete a survey template that nobody has answered.

A template with answers is kept (409), so no answer is lost: the operator's rule. So is the
template the Discord bot is running now, which `survey_active` names.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import delete, exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    SurveyActive,
    SurveyResponse,
    SurveyTemplate,
    WebSurveySubmission,
)
from app.dependencies import get_current_user, get_session

from ._access import require_survey_action, template_or_404

router = APIRouter()


async def _is_answered(session: AsyncSession, template_id: str) -> bool:
    answered = select(
        or_(
            exists().where(SurveyResponse.template_id == template_id),
            exists().where(WebSurveySubmission.template_id == template_id),
        )
    )
    return bool((await session.execute(answered)).scalar())


async def _is_running(session: AsyncSession, template_id: str) -> bool:
    running = select(exists().where(SurveyActive.template_id == template_id))
    return bool((await session.execute(running)).scalar())


@router.delete("/{template_id}", status_code=204)
async def delete_template(
    template_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> Response:
    """Delete a template. Requires delete on Staff - Surveys.

    404 for an unknown template, 409 for one with answers or the one the Discord bot runs.
    """
    await require_survey_action(current_user, session, "delete")
    await template_or_404(session, template_id)
    if await _is_answered(session, template_id):
        raise HTTPException(409, "This template has answers, so it is kept.")
    if await _is_running(session, template_id):
        raise HTTPException(409, "The Discord bot runs this template now.")
    await session.execute(
        delete(SurveyTemplate).where(SurveyTemplate.template_id == template_id)
    )
    await session.commit()
    return Response(status_code=204)

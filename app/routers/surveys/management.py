"""Create and update survey and application templates."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import SurveyTemplate
from app.dependencies import get_current_user, get_session

from ._access import require_survey_action, template_or_404
from ._helpers import extract_is_open
from .management_schemas import TemplateBody

router = APIRouter()


@router.post("/", status_code=201)
async def create_template(
    body: TemplateBody,
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Create a new survey/application template. Requires create on Staff - Surveys."""
    await require_survey_action(current_user, session, "create")

    template_id = uuid.uuid4().hex[:16]
    questions: dict[str, Any] = {
        "category": body.category,
        "description": body.description,
        "fields": [f.model_dump() for f in body.fields],
        "is_open": False,
        "visibility": None,
    }
    now = datetime.now(UTC)
    session.add(
        SurveyTemplate(
            template_id=template_id,
            title=body.title,
            questions=questions,
            created_at=now,
        )
    )
    await session.commit()

    return {
        "template_id": template_id,
        "title": body.title,
        "category": body.category,
        "description": body.description,
        "is_open": False,
        "visibility": None,
        "is_active": False,
        "response_count": 0,
        "web_response_count": 0,
        "user_submitted": False,
        "created_at": now.isoformat(),
    }


@router.put("/{template_id}")
async def update_template(
    template_id: str,
    body: TemplateBody,
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    """Update a template's title, category, description and fields. Requires edit."""
    await require_survey_action(current_user, session, "edit")
    row = await template_or_404(session, template_id)

    raw = row.questions or {}
    is_open = extract_is_open(raw)
    visibility = None if isinstance(raw, list) else raw.get("visibility")

    updated: dict[str, Any] = {
        "category": body.category,
        "description": body.description,
        "fields": [f.model_dump() for f in body.fields],
        "is_open": is_open,
        "visibility": visibility,
    }
    await session.execute(
        update(SurveyTemplate)
        .where(SurveyTemplate.template_id == template_id)
        .values(title=body.title, questions=updated)
    )
    await session.commit()

    return {
        "template_id": template_id,
        "title": body.title,
        "category": body.category,
        "description": body.description,
        "is_open": is_open,
        "visibility": visibility,
    }

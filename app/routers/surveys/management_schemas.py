"""The request bodies of the survey template management routes."""

from __future__ import annotations

from pydantic import BaseModel, Field


class OpenUpdate(BaseModel):
    is_open: bool


class VisibilityUpdate(BaseModel):
    visibility: list[str] | None


class TemplateFieldBody(BaseModel):
    id: str
    type: str
    label: str
    description: str | None = None
    required: bool = False
    options: list[str] = []
    max_choices: int = Field(default=1, ge=1)


class TemplateBody(BaseModel):
    title: str
    category: str = "survey"
    description: str | None = None
    fields: list[TemplateFieldBody] = []

"""A frenzy template names each activity and milestone once."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.routers.frenzy.schemas import TemplateBody


def _entry(name: str) -> dict[str, Any]:
    return {"name": name, "tier1": 1}


@pytest.mark.parametrize(
    ("name", "allowed"),
    [
        ("Callisto / Artio / Vorkath", True),
        ("Callisto / Artio / Vorkath / Zulrah", False),
    ],
    ids=["three", "four"],
)
def test_group_holds_at_most_three(name: str, allowed: bool) -> None:
    body = {"name": "Card", "milestones": {"killcount": [_entry(name)]}}
    if allowed:
        TemplateBody.model_validate(body)
    else:
        with pytest.raises(ValidationError, match="at most 3"):
            TemplateBody.model_validate(body)


@pytest.mark.parametrize(
    ("activities", "milestones", "unique"),
    [
        ([_entry("Wintertodt")], {"killcount": [_entry("Vorkath")]}, True),
        ([_entry("Wintertodt"), _entry("wintertodt")], {}, False),
        ([], {"killcount": [_entry("Vorkath")], "other": [_entry("Vorkath")]}, False),
        ([_entry("Tempoross")], {"killcount": [_entry("Tempoross")]}, False),
        ([], {"killcount": [_entry("Callisto / Artio"), _entry("Vorkath")]}, True),
        ([], {"killcount": [_entry("Callisto / Artio"), _entry("artio")]}, False),
    ],
    ids=[
        "unique",
        "activity-twice",
        "two-categories",
        "activity-and-milestone",
        "group-unique",
        "boss-alone-and-in-group",
    ],
)
def test_template_refuses_a_repeated_name(
    activities: list[Any], milestones: dict[str, Any], unique: bool
) -> None:
    body = {"name": "Card", "activities": activities, "milestones": milestones}
    if unique:
        TemplateBody.model_validate(body)
    else:
        with pytest.raises(ValidationError, match="more than once"):
            TemplateBody.model_validate(body)

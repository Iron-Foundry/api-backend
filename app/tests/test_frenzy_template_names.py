"""A frenzy template names each activity, milestone and card item once."""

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


def _card(name: str, *items: str) -> dict[str, Any]:
    return {"name": name, "items": [{"name": item} for item in items]}


@pytest.mark.parametrize(
    ("cards", "problem"),
    [
        ([_card("Barrows", "Ahrim's staff", "Karil's coif")], None),
        ([_card("KBD", "Dragon pickaxe"), _card("KQ", "Dragon pickaxe")], None),
        ([_card("Slayer", "Dark bow", "")], "Slayer in Easy has an item with no name"),
        ([_card("Slayer", "  ")], "Slayer in Easy has an item with no name"),
        (
            [_card("Slayer", "Alchemist's signet", "alchemist's signet ")],
            "Slayer in Easy lists alchemist's signet more than once",
        ),
    ],
    ids=["unique", "item-on-two-cards", "blank", "spaces", "repeated"],
)
def test_card_refuses_blank_or_repeated_item(
    cards: list[dict[str, Any]], problem: str | None
) -> None:
    body = {"name": "Card", "tiers": {"Easy": {"order": 0, "sources": cards}}}
    if problem is None:
        TemplateBody.model_validate(body)
    else:
        with pytest.raises(ValidationError, match=problem):
            TemplateBody.model_validate(body)

"""Live OSRSClans item, NPC and sprite shapes for the tests, one row of each kind.

Each shape copies a live answer from https://osrsclans.cc/api/v1 (2026-12-09),
with its image blocks set to null. The OSRSClans client refuses an answer that
lacks a field, so a test changes a row through these builders, never by hand.
The loot rate shapes are in `_loot_rate_shapes`.
"""

from __future__ import annotations

from typing import Any

_ITEM: dict[str, Any] = {
    "id": 995,
    "name": "Coins",
    "baseId": None,
    "examine": "Lovely money!",
    "stackable": True,
    "value": 1,
    "members": False,
    "tradeable": True,
    "weight": 2,
    "teamId": None,
    "equipSlot": None,
    "notedId": None,
    "placeholderId": 14440,
    "stackForms": [{"amount": 2, "itemId": 996}],
    "images": None,
}

_NPC: dict[str, Any] = {
    "id": 8026,
    "name": "Vorkath",
    "combatLevel": 0,
    "size": 1,
    "category": None,
    "interactable": True,
    "minimapVisible": True,
    "actions": None,
    "transformVarbit": None,
    "transformVarp": None,
    "transformIds": None,
}

_SPRITE_CATEGORY: dict[str, Any] = {
    "category": "Staticons",
    "sprites": 18,
    "spread": [],
    "spreadSizes": [],
    "spreadNames": [],
    "icon": None,
}


def page(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Return one OSRSClans page that holds all of `items`."""
    return {"items": items, "total": len(items), "limit": 50, "offset": 0}


def item(**fields: Any) -> dict[str, Any]:
    return {**_ITEM, **fields}


def npc(**fields: Any) -> dict[str, Any]:
    return {**_NPC, **fields}


def sprite_frame(frame: int, size: int, *, empty: bool = False) -> dict[str, Any]:
    return {
        "frame": frame,
        "width": size,
        "height": size,
        "empty": empty,
        "classic": None,
        "upscaled": None,
    }


def sprite(**fields: Any) -> dict[str, Any]:
    base = {"id": 197, "name": "ATTACK", "category": "Staticons"}
    return {**base, "frames": [sprite_frame(0, 25)], **fields}


def sprite_category(**fields: Any) -> dict[str, Any]:
    return {**_SPRITE_CATEGORY, **fields}

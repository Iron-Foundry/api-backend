"""ClanSocket snapshot and catalog frames, in the OSRSClans 1.15.8 schema shapes."""

from __future__ import annotations

from typing import Any

from app.tests._clansocket_shapes import ACCOUNT_HASH, RECEIVED_AT


def _frame(kind: str, data: dict[str, Any]) -> dict[str, Any]:
    return {
        "member": None,
        "event": kind,
        "id": f"evt-{kind}",
        "accountHash": ACCOUNT_HASH,
        "receivedAt": RECEIVED_AT,
        "data": {"type": kind, "hash": f"h-{kind}", **data},
    }


def catalog_frame(tasks: list[tuple[int, str, int]]) -> dict[str, Any]:
    """The task catalog, each task as (task id, tier, points)."""
    return _frame(
        "combat_achievements_catalog",
        {
            "tasks": [
                {
                    "taskId": task_id,
                    "name": f"Task {task_id}",
                    "description": "Kill a boss.",
                    "tier": tier,
                    "taskType": "Kill Count",
                    "points": points,
                    "bossId": 1,
                    "bossName": "Vorkath",
                }
                for task_id, tier, points in tasks
            ]
        },
    )


def tasks_frame(done: list[int]) -> dict[str, Any]:
    return _frame(
        "combat_achievements_snapshot",
        {
            "tierCounts": {},
            "totalCompleted": len(done),
            "completedTasks": [{"taskId": task_id} for task_id in done],
        },
    )


def log_frame(items: list[tuple[int, str]]) -> dict[str, Any]:
    return _frame(
        "collection_log_snapshot",
        {
            "itemCount": len(items),
            "items": [
                {"itemId": item_id, "name": name, "quantity": 1, "price": 0}
                for item_id, name in items
            ],
        },
    )

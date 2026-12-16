"""Keep each account's newest collection log and combat achievement snapshot, and the
combat achievement task catalog, from a ClanSocket batch.

A hardcore death's Final Stats read them (`app/services/final_stats/`).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ClansocketSnapshot, CombatAchievementTask

SNAPSHOT_KINDS = frozenset({"collection_log_snapshot", "combat_achievements_snapshot"})
CATALOG_KIND = "combat_achievements_catalog"


def snapshot_rows(frames: Sequence[ClanSocketEventFrame]) -> list[dict[str, Any]]:
    """The newest snapshot of each account and kind in the batch."""
    newest: dict[tuple[str, str], dict[str, Any]] = {}
    for frame in frames:
        if frame.event not in SNAPSHOT_KINDS or not frame.account_hash:
            continue
        key = (frame.account_hash, str(frame.event))
        if key not in newest or frame.received_at >= newest[key]["received_at"]:
            newest[key] = {
                "account_hash": frame.account_hash,
                "kind": str(frame.event),
                "data": frame.data.to_dict(),
                "received_at": frame.received_at,
            }
    return list(newest.values())


def catalog_rows(frames: Sequence[ClanSocketEventFrame]) -> list[dict[str, Any]]:
    """One row per task of the newest catalog frame in the batch."""
    catalogs = [f for f in frames if f.event == CATALOG_KIND]
    if not catalogs:
        return []
    newest = max(catalogs, key=lambda frame: frame.received_at)
    tasks = {task["taskId"]: task for task in newest.data.to_dict()["tasks"]}
    return [
        {
            "task_id": task["taskId"],
            "name": task["name"],
            "tier": task["tier"],
            "points": task["points"],
            "boss_name": task["bossName"],
        }
        for task in tasks.values()
    ]


async def note_snapshots(
    session: AsyncSession, frames: Sequence[ClanSocketEventFrame]
) -> None:
    rows = snapshot_rows(frames)
    if rows:
        stmt = insert(ClansocketSnapshot).values(rows)
        await session.execute(
            stmt.on_conflict_do_update(
                index_elements=[
                    ClansocketSnapshot.account_hash,
                    ClansocketSnapshot.kind,
                ],
                set_={
                    "data": stmt.excluded.data,
                    "received_at": stmt.excluded.received_at,
                },
                where=ClansocketSnapshot.received_at <= stmt.excluded.received_at,
            )
        )
    tasks = catalog_rows(frames)
    if tasks:
        stmt = insert(CombatAchievementTask).values(tasks)
        await session.execute(
            stmt.on_conflict_do_update(
                index_elements=[CombatAchievementTask.task_id],
                set_={
                    column: stmt.excluded[column]
                    for column in ("name", "tier", "points", "boss_name")
                },
            )
        )

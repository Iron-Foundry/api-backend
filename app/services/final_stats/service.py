"""A member's Final Stats facts: the notable drops the clan saw, the collection log
and the combat achievements of the newest ClanSocket snapshots.

Skills, kill counts and clues come from Wise Old Man in discord-utils.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import BigInteger, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import (
    ClansocketAccount,
    ClansocketSnapshot,
    CombatAchievementTask,
    Event,
    UserAccount,
)

from .parts import combat_achievements, rarest_items
from .rarity import collection_log_rarity
from .schemas import CollectionLogOut, FinalStatsOut, NotableItemOut

NOTABLE_LIMIT = 20


async def notable_items(session: AsyncSession, rsn: str) -> list[NotableItemOut]:
    """The member's most valuable loot drops, each item once, by name or linked account."""
    name = Event.data["item_name"].astext
    value = func.max(Event.data["coin_value"].astext.cast(BigInteger))
    accounts = select(UserAccount.id).where(func.lower(UserAccount.rsn) == rsn.lower())
    rows = await session.execute(
        select(name, value)
        .where(
            Event.type == "loot",
            Event.data["coin_value"].astext.is_not(None),
            (func.lower(Event.player_name) == rsn.lower())
            | Event.user_account_id.in_(accounts),
        )
        .group_by(name)
        .order_by(value.desc())
        .limit(NOTABLE_LIMIT)
    )
    return [NotableItemOut(item_name=n, coin_value=v) for n, v in rows if n]


async def _snapshots(session: AsyncSession, rsn: str) -> dict[str, dict[str, Any]]:
    account_hash = (
        select(ClansocketAccount.account_hash)
        .where(func.lower(ClansocketAccount.rsn) == rsn.lower())
        .order_by(ClansocketAccount.seen_at.desc())
        .limit(1)
        .scalar_subquery()
    )
    rows = await session.execute(
        select(ClansocketSnapshot.kind, ClansocketSnapshot.data).where(
            ClansocketSnapshot.account_hash == account_hash
        )
    )
    return dict(rows.tuples().all())


async def _tasks(session: AsyncSession) -> list[tuple[int, str, int]]:
    rows = await session.execute(
        select(
            CombatAchievementTask.task_id,
            CombatAchievementTask.tier,
            CombatAchievementTask.points,
        )
    )
    return [(task_id, tier, points) for task_id, tier, points in rows]


async def final_stats(session: AsyncSession, valkey: Valkey, rsn: str) -> FinalStatsOut:
    notable = await notable_items(session, rsn)
    snapshots = await _snapshots(session, rsn)
    log = snapshots.get("collection_log_snapshot")
    collection_log = None
    if log is not None:
        shown = {item.item_name.casefold() for item in notable}
        rarest = rarest_items(log["items"], await collection_log_rarity(valkey), shown)
        collection_log = CollectionLogOut(item_count=log["itemCount"], rarest=rarest)
    tasks = snapshots.get("combat_achievements_snapshot")
    achievements = None
    if tasks is not None:
        done = {int(task["taskId"]) for task in tasks["completedTasks"]}
        achievements = combat_achievements(await _tasks(session), done)
    return FinalStatsOut(
        rsn=rsn,
        notable_items=notable,
        collection_log=collection_log,
        combat_achievements=achievements,
    )

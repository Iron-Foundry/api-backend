"""Loot from an account hash with no RSN yet, held until its `identity` arrives."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from osrsclans.models.loot_event import LootEvent
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    ClansocketAccount,
    ClansocketHeldLoot,
    FrenzyEvent,
    FrenzyTemplate,
)

from ._clansocket_match import card_match

HELD_LOOT_KEEP = timedelta(days=30)


@dataclass(frozen=True, slots=True)
class LootDrop:
    """One loot event, with the account hash and the frame it came in."""

    account_hash: str
    loot: LootEvent
    frame_id: str | None
    received_at: datetime


async def _active_tiers(session: AsyncSession) -> list[Mapping[str, Any]]:
    rows = await session.execute(
        select(FrenzyTemplate.tiers)
        .join(FrenzyEvent, FrenzyEvent.template_id == FrenzyTemplate.id)
        .where(FrenzyEvent.is_active.is_(True))
    )
    return [tiers for tiers in rows.scalars() if tiers]


def _is_on_a_card(drop: LootDrop, tiers: list[Mapping[str, Any]]) -> bool:
    return any(
        card_match(card, None, item.name) is not None
        for card in tiers
        for item in drop.loot.items
    )


async def hold_unnamed(
    session: AsyncSession, drops: Sequence[LootDrop], now: datetime
) -> int:
    """Store each drop with an item on an active card; returns how many it held.

    Held drops older than `HELD_LOOT_KEEP` are removed.
    """
    await session.execute(
        delete(ClansocketHeldLoot).where(
            ClansocketHeldLoot.received_at < now - HELD_LOOT_KEEP
        )
    )
    if not drops:
        return 0
    tiers = await _active_tiers(session)
    held = [
        ClansocketHeldLoot(
            account_hash=drop.account_hash,
            frame_id=drop.frame_id,
            loot=drop.loot.to_dict(),
            received_at=drop.received_at,
        )
        for drop in drops
        if _is_on_a_card(drop, tiers)
    ]
    session.add_all(held)
    return len(held)


async def release_named(session: AsyncSession) -> list[LootDrop]:
    """Remove and return the held drops whose account hash now has an RSN.

    One `DELETE ... RETURNING` claims the rows, so two workers never both
    release the same drop.
    """
    named = select(ClansocketAccount.account_hash)
    claimed = await session.execute(
        delete(ClansocketHeldLoot)
        .where(ClansocketHeldLoot.account_hash.in_(named))
        .returning(
            ClansocketHeldLoot.account_hash,
            ClansocketHeldLoot.loot,
            ClansocketHeldLoot.frame_id,
            ClansocketHeldLoot.received_at,
        )
    )
    rows = sorted(claimed.tuples(), key=lambda row: row[3])
    return [
        LootDrop(account_hash, LootEvent.from_dict(loot), frame_id, received_at)
        for account_hash, loot, frame_id, received_at in rows
    ]

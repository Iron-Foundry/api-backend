from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta

from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame
from osrsclans.models.identity_event import IdentityEvent
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ClansocketAccount, ClansocketDelivery

# OSRSClans sends a failed batch again after 1, 5 and 30 minutes, then drops it.
DELIVERY_KEEP = timedelta(days=1)


async def claim_delivery(
    session: AsyncSession, delivery_id: str, now: datetime
) -> bool:
    """True when this delivery id is new; the claim also drops ids past the window."""
    claim = (
        insert(ClansocketDelivery)
        .values(delivery_id=delivery_id, received_at=now)
        .on_conflict_do_nothing()
        .returning(ClansocketDelivery.delivery_id)
    )
    claimed = (await session.execute(claim)).scalar_one_or_none()
    await session.execute(
        delete(ClansocketDelivery).where(
            ClansocketDelivery.received_at < now - DELIVERY_KEEP
        )
    )
    return claimed is not None


async def note_identities(
    session: AsyncSession, frames: Sequence[ClanSocketEventFrame]
) -> None:
    """Store the newest RSN each `identity` event names for its account hash."""
    newest: dict[str, dict[str, object]] = {}
    for frame in frames:
        if isinstance(frame.data, IdentityEvent):
            newest[frame.data.account_hash] = {
                "account_hash": frame.data.account_hash,
                "rsn": frame.data.rsn,
                "seen_at": frame.received_at,
            }
    if not newest:
        return
    upsert = insert(ClansocketAccount).values(list(newest.values()))
    await session.execute(
        upsert.on_conflict_do_update(
            index_elements=[ClansocketAccount.account_hash],
            set_={"rsn": upsert.excluded.rsn, "seen_at": upsert.excluded.seen_at},
        )
    )


async def hash_for_rsn(session: AsyncSession, rsn: str) -> str | None:
    """The account hash an `identity` event named most lately for the RSN, any case."""
    return (
        await session.execute(
            select(ClansocketAccount.account_hash)
            .where(func.lower(ClansocketAccount.rsn) == rsn.lower())
            .order_by(ClansocketAccount.seen_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def rsns_by_hash(session: AsyncSession, hashes: set[str]) -> dict[str, str]:
    """The stored RSN of each account hash that has one."""
    rows = await session.execute(
        select(ClansocketAccount.account_hash, ClansocketAccount.rsn).where(
            ClansocketAccount.account_hash.in_(hashes)
        )
    )
    return dict(rows.tuples().all())

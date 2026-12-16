from __future__ import annotations

from datetime import datetime

from osrsclans.models.identity_event import IdentityEvent
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ClansocketAccount
from app.services.clansocket.batch import ClansocketBatch
from app.services.clansocket.frame_member import frame_member_rsn


def _frame_rsns(batch: ClansocketBatch) -> dict[str, tuple[str, datetime]]:
    named: dict[str, tuple[str, datetime]] = {}
    for frame in batch.frames:
        rsn = frame_member_rsn(frame)
        if rsn is not None and frame.account_hash:
            named[frame.account_hash] = (rsn, frame.received_at)
    for loose in batch.loose_identities:
        named[loose.account_hash] = (loose.rsn, loose.received_at)
    for frame in batch.frames:
        if isinstance(frame.data, IdentityEvent):
            named[frame.data.account_hash] = (frame.data.rsn, frame.received_at)
    return named


def _renames(stored: dict[str, str], newest: dict[str, str]) -> dict[str, str]:
    return {
        stored[account_hash]: rsn
        for account_hash, rsn in newest.items()
        if account_hash in stored and stored[account_hash].lower() != rsn.lower()
    }


async def note_identities(
    session: AsyncSession, batch: ClansocketBatch
) -> dict[str, str]:
    """Store the RSN each frame names for its account hash.

    An `identity` event wins over a frame's `member` in the same batch, and so
    does an `identity` frame the client models refused. Returns each old RSN
    that a known account hash now names differently, mapped to the new RSN.
    """
    named = _frame_rsns(batch)
    if not named:
        return {}
    stored = await rsns_by_hash(session, set(named))
    rows = [
        {"account_hash": account_hash, "rsn": rsn, "seen_at": seen_at}
        for account_hash, (rsn, seen_at) in named.items()
    ]
    upsert = insert(ClansocketAccount).values(rows)
    await session.execute(
        upsert.on_conflict_do_update(
            index_elements=[ClansocketAccount.account_hash],
            set_={"rsn": upsert.excluded.rsn, "seen_at": upsert.excluded.seen_at},
        )
    )
    return _renames(stored, {h: rsn for h, (rsn, _) in named.items()})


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

"""Names for account hashes that no frame named, from the clan's proven members."""

from __future__ import annotations

from datetime import datetime

from loguru import logger
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ClansocketAccount
from app.services.osrsclans.clansocket_members import proven_members
from app.services.osrsclans.client import OsrsClansError

from ._clansocket_accounts import rsns_by_hash


async def _read_proven() -> dict[str, str]:
    try:
        return await proven_members()
    except OsrsClansError as exc:
        # A held drop still scores on a later `identity` or `member`, and a lost
        # game line does not undo a stored submission.
        logger.warning("ClanSocket proven members not read: {}", exc)
        return {}


async def name_unknown_hashes(
    session: AsyncSession, hashes: set[str], now: datetime
) -> None:
    """Store the proven RSN of each hash that has none yet.

    One OSRSClans request runs only when a hash has no stored RSN.
    """
    if not hashes or not hashes - (await rsns_by_hash(session, hashes)).keys():
        return
    members = await _read_proven()
    if not members:
        return
    rows = [
        {"account_hash": account_hash, "rsn": rsn, "seen_at": now}
        for account_hash, rsn in members.items()
    ]
    await session.execute(
        insert(ClansocketAccount).values(rows).on_conflict_do_nothing()
    )


async def proven_hash_for_rsn(rsn: str) -> str | None:
    """The account hash OSRSClans proved for the RSN, any case; None when unproven."""
    members = await _read_proven()
    wanted = rsn.lower()
    return next((h for h, name in members.items() if name.lower() == wanted), None)

"""One WOM read of a live competition per 30 minutes, shared by every worker and the Sync button."""

from __future__ import annotations

from valkey.asyncio import Valkey

READ_GAP_SECONDS = 30 * 60


def _key(comp_id: int) -> str:
    return f"frenzy:wom_read:{comp_id}"


async def claim_read(valkey: Valkey, comp_id: int) -> bool:
    """True when no read of the competition ran in the last 30 minutes; claims this one."""
    return bool(await valkey.set(_key(comp_id), "1", ex=READ_GAP_SECONDS, nx=True))


async def minutes_to_next_read(valkey: Valkey, comp_id: int) -> int:
    """Whole minutes until the competition may be read again, at least 1."""
    seconds = await valkey.ttl(_key(comp_id))
    return max(1, -(-int(seconds) // 60)) if seconds and seconds > 0 else 1

"""The background sync reads a live competition at most once per 30 minutes, across
every worker. The Sync button always reads and restarts the 30 minutes."""

from __future__ import annotations

from valkey.asyncio import Valkey

READ_GAP_SECONDS = 30 * 60


def _key(comp_id: int) -> str:
    return f"frenzy:wom_read:{comp_id}"


async def claim_read(valkey: Valkey, comp_id: int) -> bool:
    """True when no read of the competition ran in the last 30 minutes; claims this one."""
    return bool(await valkey.set(_key(comp_id), "1", ex=READ_GAP_SECONDS, nx=True))


async def restart_read_gap(valkey: Valkey, comp_id: int) -> None:
    """Record a read now, so the background sync waits 30 minutes from it."""
    await valkey.set(_key(comp_id), "1", ex=READ_GAP_SECONDS)

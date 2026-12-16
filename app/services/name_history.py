"""Fill a renamed account's RSN history from Wise Old Man, and link its old event rows."""

from __future__ import annotations

from loguru import logger
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models import UserAccount
from app.services.http import WiseOldManHandler, WomPriority
from app.services.rsn_cascade import backfill_event_user_account


async def _approved_old_names(api_key: str | None, rsn: str) -> list[str] | None:
    try:
        async with WiseOldManHandler(api_key=api_key, priority=WomPriority.LOW) as wom:
            name_changes = await wom.get_player_name_changes(rsn)
    except Exception as exc:
        # The rename already happened; a missing history must not undo it.
        logger.warning("Name history for {} not fetched: {}", rsn, exc)
        return None
    return [c["oldName"] for c in name_changes if c.get("status") == "approved"]


async def backfill_name_history(
    session_factory: async_sessionmaker[AsyncSession],
    api_key: str | None,
    new_rsn: str,
) -> None:
    """Overwrite the account's `rsn_history` with WOM's approved old names."""
    history = await _approved_old_names(api_key, new_rsn)
    if not history:
        return
    async with session_factory() as session:
        account_id = await session.scalar(
            select(UserAccount.id).where(func.lower(UserAccount.rsn) == new_rsn.lower())
        )
        if not account_id:
            return
        await session.execute(
            update(UserAccount)
            .where(UserAccount.id == account_id)
            .values(rsn_history=history)
        )
        await backfill_event_user_account(session, account_id, [new_rsn, *history])
        await session.commit()
    logger.info("Backfilled {} history entries for {}", len(history), new_rsn)

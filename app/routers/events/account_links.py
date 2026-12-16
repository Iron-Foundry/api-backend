"""Link the stored clan events of a batch to their Discord accounts by RSN."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

_LINKS = (
    "UPDATE events e SET user_id = u.discord_user_id"
    " FROM (SELECT discord_user_id, lower(rsn) AS rsn_lower FROM user_accounts"
    "       UNION SELECT discord_user_id, lower(rsn) FROM users WHERE rsn IS NOT NULL) u"
    " WHERE replace(lower(e.player_name), chr(160), ' ') = u.rsn_lower AND e.user_id IS NULL",
    "UPDATE events e SET user_account_id = ua.id FROM user_accounts ua"
    " WHERE replace(lower(e.player_name), chr(160), ' ') = lower(ua.rsn) AND e.user_account_id IS NULL",
    "UPDATE coffer_events ce SET user_account_id = ua.id FROM user_accounts ua"
    " WHERE lower(ce.player_name) = lower(ua.rsn) AND ce.user_account_id IS NULL",
    "UPDATE membership_events me SET user_account_id = ua.id FROM user_accounts ua"
    " WHERE lower(me.player_name) = lower(ua.rsn) AND me.user_account_id IS NULL",
)


async def link_event_accounts(session: AsyncSession) -> None:
    """Fill the account ids of unlinked event, coffer and membership rows."""
    for statement in _LINKS:
        await session.execute(text(statement))

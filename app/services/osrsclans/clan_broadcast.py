"""Game chat lines through the OSRSClans ClanSocket broadcast route, sent with the clan token.

The route shows the text as a game message in the clan members' game chat. With
an account hash it reaches that member's plugins only. Without one it reaches
every member online with the plugin.
"""

from __future__ import annotations

from osrsclans.models.broadcast_in import BroadcastIn
from osrsclans.types import UNSET

from app.services.osrsclans.clan_owner import clan_owner_send


async def broadcast_line(message: str, account_hash: str | None = None) -> int:
    """Show one line in game, to one member or the whole clan; returns the plugins reached.

    Raises `OsrsClansError` when OSRSClans refuses or cannot be reached.
    """
    body = BroadcastIn(message=message, account_hash=account_hash or UNSET)
    answer = await clan_owner_send(
        lambda api, slug: api.create_clansocket_broadcast(slug, body=body),
        "broadcast",
    )
    return answer.delivered

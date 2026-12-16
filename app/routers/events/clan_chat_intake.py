"""One clan chat line into the feed: a broadcast to its handler, a member line to the relay.

TrackScape (`/ccingest`) and ClanSocket (`/clansocket/batches`) both call these,
after their own dedupe.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.models.clan_chat import ClanChatPayload
from app.services import parser
from app.services.ccingest_metrics import collector as ccingest_collector
from app.services.dispatcher import publish
from app.services.parser import BroadcastType

from ._broadcast_achievements import handle_achievement, handle_pet
from ._broadcast_clan import (
    handle_clan_leave,
    handle_coffer,
    handle_hcim_death,
    handle_new_member,
)
from ._broadcast_loot import handle_clue_item, handle_loot, handle_loot_key
from ._broadcast_misc import (
    handle_league_area,
    handle_league_rank,
    handle_league_relic,
    handle_pk,
    handle_unknown,
)
from ._broadcast_stats import (
    handle_collection_log,
    handle_level_up,
    handle_personal_best,
    handle_xp_milestone,
)
from ._helpers import any_opted_out, broadcast_player_names, now

_BROADCAST_HANDLERS = {
    BroadcastType.LOOT: handle_loot,
    BroadcastType.LOOT_KEY: handle_loot_key,
    BroadcastType.CLUE_ITEM: handle_clue_item,
    BroadcastType.LEVEL_UP: handle_level_up,
    BroadcastType.XP_MILESTONE: handle_xp_milestone,
    BroadcastType.COLLECTION_LOG: handle_collection_log,
    BroadcastType.PERSONAL_BEST: handle_personal_best,
    BroadcastType.QUEST: handle_achievement,
    BroadcastType.DIARY: handle_achievement,
    BroadcastType.COMBAT_ACHIEVEMENT: handle_achievement,
    BroadcastType.PET: handle_pet,
    BroadcastType.NEW_MEMBER: handle_new_member,
    BroadcastType.LEFT_CLAN: handle_clan_leave,
    BroadcastType.EXPELLED: handle_clan_leave,
    BroadcastType.COFFER_DONATION: handle_coffer,
    BroadcastType.COFFER_WITHDRAWAL: handle_coffer,
    BroadcastType.HCIM_DEATH: handle_hcim_death,
    BroadcastType.PK: handle_pk,
    BroadcastType.LEAGUE_RELIC: handle_league_relic,
    BroadcastType.LEAGUE_RANK: handle_league_rank,
    BroadcastType.LEAGUE_AREA: handle_league_area,
}


async def handle_broadcast(
    payload: ClanChatPayload,
    clan: dict[str, Any],
    session: AsyncSession,
    valkey: Valkey,
) -> None:
    """Classify a clan broadcast and store it, unless a named player opted out."""
    kind = parser.classify(payload.message)
    ccingest_collector.record(kind.value)

    if await any_opted_out(session, broadcast_player_names(kind, payload.message)):
        return

    handler = _BROADCAST_HANDLERS.get(kind, handle_unknown)
    await handler(payload, clan, session, valkey, now())


async def relay_chat(valkey: Valkey, payload: ClanChatPayload) -> None:
    """Publish a member's line for the Discord relay."""
    ccingest_collector.record("chat")
    await publish(
        valkey,
        "chat",
        {
            "player_name": payload.sender,
            "rank": payload.rank,
            "raw_message": payload.message,
            "timestamp": now().isoformat(),
        },
    )

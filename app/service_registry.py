"""The background services the lifespan starts, keyed by their toggle name."""

from __future__ import annotations

import os
from typing import Any

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from valkey.asyncio import Valkey

from app.services.cc_dispatch import CcDispatchService
from app.services.clan_stats import ClanStatsService
from app.services.competition_schedule import CompetitionScheduleService
from app.services.competition_snapshot import CompetitionSnapshotService
from app.services.discord_chat import DiscordChatService
from app.services.efficiency_rates import EfficiencyRatesService
from app.services.frenzy_draft_live import DraftLiveService
from app.services.frenzy_wom_sync import FrenzyWomSyncService
from app.services.metric_compaction import MetricCompactionService
from app.services.music_live import MusicStateService
from app.services.music_stats import MusicStatsService
from app.services.name_change import WomNameChangeService
from app.services.party_expiry import PartyExpiryService
from app.services.ranking_service import RankingService

WOM_GROUP_ID = os.getenv("WOM_GROUP_ID")
WOM_GROUP_KEY = os.getenv("WOM_GROUP_KEY")
WOM_API_KEY = os.getenv("WOM_API_KEY")
WOM_CLAN_NAME = os.getenv("WOM_CLAN_NAME", "Iron Foundry")


def _wom_services(
    session_factory: async_sessionmaker[AsyncSession] | None, valkey: Valkey
) -> dict[str, Any]:
    """The services that need a WOM group, all None when WOM_GROUP_ID is unset."""
    keys = (
        "wom_name_change",
        "clan_stats",
        "ranking",
        "competition_snapshot",
        "competition_schedule",
        "efficiency_rates",
        "frenzy_wom_sync",
    )
    if not WOM_GROUP_ID:
        logger.warning(
            "WOM_GROUP_ID not set - name change, clan stats, ranking and snapshot services disabled"
        )
        return dict.fromkeys(keys)
    group_id = int(WOM_GROUP_ID)
    schedule = None
    if WOM_GROUP_KEY:
        schedule = CompetitionScheduleService(
            session_factory,
            valkey,
            group_id,
            WOM_GROUP_KEY,
            api_key=WOM_API_KEY,
            discord_contact=os.getenv("WOM_DISCORD_CONTACT"),
        )
    return {
        "wom_name_change": WomNameChangeService(
            session_factory, group_id, WOM_GROUP_KEY, WOM_CLAN_NAME, api_key=WOM_API_KEY
        ),
        "clan_stats": ClanStatsService(session_factory),
        "ranking": RankingService(session_factory, group_id, api_key=WOM_API_KEY),
        "competition_snapshot": CompetitionSnapshotService(session_factory, valkey),
        "competition_schedule": schedule,
        "efficiency_rates": EfficiencyRatesService(session_factory),
        "frenzy_wom_sync": FrenzyWomSyncService(session_factory, valkey, WOM_GROUP_KEY),
    }


def build_service_registry(
    valkey_uri: str,
    valkey: Valkey,
    session_factory: async_sessionmaker[AsyncSession] | None,
) -> dict[str, Any]:
    """Every toggleable background service, None where its settings are missing."""
    wom = _wom_services(session_factory, valkey)
    return {
        "cc_dispatch": CcDispatchService(valkey_uri),
        "discord_chat": DiscordChatService(valkey_uri, session_factory),
        "music_state": MusicStateService(valkey_uri, valkey),
        "music_stats": MusicStatsService(valkey_uri, session_factory),
        "party_expiry": PartyExpiryService(session_factory),
        "metric_compaction": MetricCompactionService(session_factory),
        "wom_name_change": wom["wom_name_change"],
        "clan_stats": wom["clan_stats"],
        "ranking": wom["ranking"],
        "competition_snapshot": wom["competition_snapshot"],
        "competition_schedule": wom["competition_schedule"],
        "efficiency_rates": wom["efficiency_rates"],
        "frenzy_wom_sync": wom["frenzy_wom_sync"],
        "frenzy_draft_live": DraftLiveService(valkey_uri),
    }

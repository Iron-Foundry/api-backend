"""SQLAlchemy ORM models - canonical PostgreSQL schema definition.

These classes mirror the tables created by the Alembic migrations and act as
the single source of truth for alembic autogenerate.
"""

from .assets import Asset
from .badges import Badge, UserBadge
from .base import Base
from .calendar import CalendarBanner, DiscordEvent
from .clan import ClanStats, WomClanRank
from .clansocket import ClansocketAccount, ClansocketDelivery, ClansocketHeldLoot
from .clansocket_snapshots import ClansocketSnapshot, CombatAchievementTask
from .config import Config
from .content import (
    ContentCategory,
    ContentCollaborator,
    ContentEntry,
    ContentEntryReaction,
    ContentEntryVersion,
)
from .discord import RolePanel
from .events import CofferEvent, Event, Leaderboard, MembershipEvent, Metric
from .feedback import Feedback, FeedbackReaction, FeedbackReply
from .frenzy import FrenzyEvent, FrenzyTemplate, FrenzyTemplateVersion
from .frenzy_discord import FrenzyDiscordEvent, FrenzyDiscordTeam
from .frenzy_roster import FrenzyDraft, FrenzySignup, FrenzyTeam
from .frenzy_submissions import FrenzySubmission
from .frenzy_team_plan import FrenzySourceFlag, FrenzyTeamPriority
from .frenzy_votes import FrenzyVote
from .gains import BulkGainsBatch, PlayerBulkGains
from .goals import MemberGoals
from .music import (
    MusicCounter,
    MusicTrackPlay,
    Playlist,
    PlaylistTrack,
)
from .parties import (
    PartyChatMessageDB,
    PartyDB,
    PartyMemberDB,
    PartyNotificationPreferences,
)
from .ranking import CompetitionSnapshot, PlayerRanking, PlayerSnapshot
from .reference_data import EfficiencyRate, SourceKillRate
from .runelite_configs import RuneLiteConfig
from .service_metrics import MetricRecord, MetricRecordCompact, ServiceStatus
from .surveys import SurveyActive, SurveyResponse, SurveyTemplate, WebSurveySubmission
from .tickets import Ticket, Transcript
from .tilerace import (
    TileRaceCompletion,
    TileRaceEvent,
    TileRaceRoll,
    TileRaceSignup,
    TileRaceSubmission,
    TileRaceTeam,
    TileRepositoryTile,
)
from .users import User, UserAccount
from .wom_metric_names import WomMetricName

__all__ = [
    "Asset",
    "Badge",
    "Base",
    "BulkGainsBatch",
    "CalendarBanner",
    "ClanStats",
    "ClansocketAccount",
    "ClansocketDelivery",
    "ClansocketHeldLoot",
    "ClansocketSnapshot",
    "CofferEvent",
    "CombatAchievementTask",
    "CompetitionSnapshot",
    "Config",
    "ContentCategory",
    "ContentCollaborator",
    "ContentEntry",
    "ContentEntryReaction",
    "ContentEntryVersion",
    "DiscordEvent",
    "EfficiencyRate",
    "Event",
    "Feedback",
    "FeedbackReaction",
    "FeedbackReply",
    "FrenzyDiscordEvent",
    "FrenzyDiscordTeam",
    "FrenzyDraft",
    "FrenzyEvent",
    "FrenzySignup",
    "FrenzySourceFlag",
    "FrenzySubmission",
    "FrenzyTeam",
    "FrenzyTeamPriority",
    "FrenzyTemplate",
    "FrenzyTemplateVersion",
    "FrenzyVote",
    "Leaderboard",
    "MemberGoals",
    "MembershipEvent",
    "Metric",
    "MetricRecord",
    "MetricRecordCompact",
    "MusicCounter",
    "MusicTrackPlay",
    "PartyChatMessageDB",
    "PartyDB",
    "PartyMemberDB",
    "PartyNotificationPreferences",
    "PlayerBulkGains",
    "PlayerRanking",
    "PlayerSnapshot",
    "Playlist",
    "PlaylistTrack",
    "RolePanel",
    "RuneLiteConfig",
    "ServiceStatus",
    "SourceKillRate",
    "SurveyActive",
    "SurveyResponse",
    "SurveyTemplate",
    "Ticket",
    "TileRaceCompletion",
    "TileRaceEvent",
    "TileRaceRoll",
    "TileRaceSignup",
    "TileRaceSubmission",
    "TileRaceTeam",
    "TileRepositoryTile",
    "Transcript",
    "User",
    "UserAccount",
    "UserBadge",
    "WebSurveySubmission",
    "WomClanRank",
    "WomMetricName",
]

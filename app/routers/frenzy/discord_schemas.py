"""The wire shapes of the frenzy Discord seam: the bot's result and the staff status."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

VOICE_CHANNELS_PER_TEAM = 3


class FrenzyDiscordTeamResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    team_id: int
    role_id: int | None = None
    category_id: int | None = None
    general_channel_id: int | None = None
    planning_channel_id: int | None = None
    drops_channel_id: int | None = None
    voice_channel_ids: list[int] = Field(
        default_factory=list, max_length=VOICE_CHANNELS_PER_TEAM
    )


class FrenzyDiscordResult(BaseModel):
    """The ids discord-server holds for an event. A teardown reports every id null."""

    model_config = ConfigDict(extra="forbid")

    category_id: int | None = None
    rules_channel_id: int | None = None
    standings_channel_id: int | None = None
    announcements_channel_id: int | None = None
    rules_message_id: int | None = None
    teams: list[FrenzyDiscordTeamResult] = Field(default_factory=list)

    def is_cleared(self) -> bool:
        ids = (
            self.category_id,
            self.rules_channel_id,
            self.standings_channel_id,
            self.announcements_channel_id,
            self.rules_message_id,
        )
        return all(i is None for i in ids) and not self.teams


class FrenzyStandingsReport(BaseModel):
    """The standings message the bot posted or edited, or null when it could not."""

    model_config = ConfigDict(extra="forbid")

    standings_message_id: int | None


class FrenzyDiscordStatus(BaseModel):
    """Whether the event has its Discord channels, and how many teams have theirs."""

    provisioned: bool
    team_count: int
    provisioned_team_count: int


class FrenzyDiscordQueued(BaseModel):
    queued: str

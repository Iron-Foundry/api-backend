"""The shapes of the calendar: its events, and what the site and the bot send."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

SiteKind = Literal["competition", "frenzy", "tilerace"]
EventKind = Literal["competition", "frenzy", "tilerace", "discord"]
Snowflake = Annotated[str, Field(pattern=r"^\d{1,20}$")]

# The limits Discord sets on a scheduled event.
NAME_MAX = 100
TEXT_MAX = 1000
LOCATION_MAX = 100


class CalendarTeam(BaseModel):
    name: str
    points: float
    icon_url: str | None


class TileRaceBoard(BaseModel):
    team_size: int
    grid_cols: int
    grid_rows: int
    dice_count: int
    dice_sides: int


class CalendarEvent(BaseModel):
    """One event. A site event and its Discord event are one entry of the site's kind."""

    kind: EventKind
    id: str
    title: str
    starts_at: AwareDatetime
    ends_at: AwareDatetime | None
    text: str | None = None
    path: str | None = Field(default=None, description="The path of its site page.")
    discord_url: str | None = None
    metrics: list[str] = []
    where: str | None = None
    channel_id: str | None = Field(
        default=None, description="The voice channel of a Discord event."
    )
    host: str | None = None
    interested: int | None = None
    interested_names: list[str] = []
    players: int | None = None
    teams: list[CalendarTeam] = []
    board: TileRaceBoard | None = None
    banner_url: str | None = Field(
        default=None,
        description="A path of this API, or the full address of a Discord cover.",
    )


class VoiceChannel(BaseModel):
    id: str
    name: str


class CalendarEvents(BaseModel):
    events: list[CalendarEvent]
    has_competitions: bool = Field(
        description="False while the competitions load from Wise Old Man."
    )


class _Inbound(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DiscordEventBody(_Inbound):
    """A Discord event as staff write it, in a voice channel or at a location."""

    name: str = Field(min_length=1, max_length=NAME_MAX)
    description: str = Field(default="", max_length=TEXT_MAX)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    channel_id: Snowflake | None = None
    location: str | None = Field(default=None, min_length=1, max_length=LOCATION_MAX)

    @model_validator(mode="after")
    def check_times_and_place(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("The event must end after it starts.")
        if (self.channel_id is None) == (self.location is None):
            raise ValueError("Choose a voice channel or write a location.")
        return self


class DiscordEventReport(_Inbound):
    """One scheduled event as the bot reads it from Discord."""

    id: Snowflake
    name: str
    description: str
    starts_at: AwareDatetime
    ends_at: AwareDatetime | None
    location: str | None
    channel_id: Snowflake | None
    channel_name: str | None
    host_name: str | None
    interested: int = Field(ge=0)
    interested_names: list[str]
    image_url: str | None
    url: str


class DiscordEventsReport(_Inbound):
    """All scheduled events of the server. An event not listed is over or cancelled."""

    events: list[DiscordEventReport]


class CoverReport(_Inbound):
    """The cover image Discord made of a banner."""

    kind: SiteKind
    event_id: int
    banner_path: str
    image_url: str


class SiteEventForDiscord(BaseModel):
    """A site event as its Discord event must look. `location` is its page and its key."""

    kind: SiteKind
    event_id: int
    name: str
    description: str
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    location: str
    banner_path: str | None
    cover_url: str | None


class SiteEventsForDiscord(BaseModel):
    site_url: str
    events: list[SiteEventForDiscord]

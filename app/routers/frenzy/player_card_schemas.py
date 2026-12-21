"""The wire shape of `GET /frenzy/active/players`, the frenzy player cards."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Out(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PointsByKindOut(_Out):
    items: float = 0.0
    multipliers: float = 0.0
    frenzy: float = 0.0
    activities: float = 0.0
    milestones: float = 0.0


class PlayerSourceOut(_Out):
    name: str
    group: Literal["card", "activity", "milestone"]
    parts: PointsByKindOut


class StatDayOut(_Out):
    day: date
    points: int
    ehb: float
    ehp: float


class EventGainsOut(_Out):
    ehb: float
    ehp: float
    xp: int


class AccountOut(_Out):
    type: str
    level: int
    xp: int
    ehb: float
    ehp: float


class CardKcOut(_Out):
    card: str
    kc: int | None = Field(
        description="Kill count at the event end; null without a WOM metric."
    )


class LuckOut(_Out):
    drops: int
    expected: float
    ratio: float | None = Field(
        description="Drops over expected drops; null with no kills."
    )


class PlayerStatsOut(_Out):
    days: list[StatDayOut]
    event: EventGainsOut
    account: AccountOut
    cards: list[CardKcOut]
    luck: LuckOut
    points_per_ehb: int | None


class PlayerDropOut(_Out):
    icon_url: str = Field(description="The card item's image.")
    drop_denom: int | None = Field(
        description="The item's drop rate, one in this many."
    )
    price: int | None = Field(
        description="The Grand Exchange price from OSRSClans; null before the first build."
    )


class PlayerCardOut(_Out):
    rsn: str
    team_slug: str
    clan_rank: str | None
    total: float
    sources: list[PlayerSourceOut]
    drops: list[PlayerDropOut] = Field(
        description="The player's rarest distinct items, rarest first, at most 12."
    )
    stats: PlayerStatsOut | None = Field(
        description="Null for a player outside the clan's WOM group, or before the first build."
    )


class PlayerCardTeamOut(_Out):
    slug: str
    name: str
    icon_url: str | None


class PlayerCardModelsOut(_Out):
    bosses: dict[str, str | None] = Field(description="Each boss card's GLB address.")
    gear: dict[str, str] = Field(description="Each clan rank's gear GLB address.")


class PlayerCardsOut(_Out):
    event_name: str
    teams: list[PlayerCardTeamOut]
    players: list[PlayerCardOut]
    models: PlayerCardModelsOut | None
    stats_built_at: datetime | None

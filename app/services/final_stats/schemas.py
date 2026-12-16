"""The wire shape of a member's Final Stats: the facts Wise Old Man does not hold."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class NotableItemOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_name: str
    coin_value: int


class CollectionLogItemOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: int
    name: str
    one_in: int | None


class CollectionLogOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_count: int
    rarest: list[CollectionLogItemOut]


class CombatAchievementTierOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tier: str
    done: int
    total: int


class CombatAchievementsOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tiers: list[CombatAchievementTierOut]
    points: int


class FinalStatsOut(BaseModel):
    """None for a part with no ClanSocket snapshot of the member."""

    model_config = ConfigDict(extra="forbid")

    rsn: str
    notable_items: list[NotableItemOut]
    collection_log: CollectionLogOut | None
    combat_achievements: CombatAchievementsOut | None

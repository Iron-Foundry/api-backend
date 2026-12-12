"""The wire shapes of a frenzy team's priority list and source flags."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

MAX_PRIORITIES = 100


class PlanSource(BaseModel):
    """A card source, by its tier and its name."""

    model_config = ConfigDict(extra="forbid")

    tier: str = Field(min_length=1, max_length=100)
    source_name: str = Field(min_length=1, max_length=200)


class PriorityEntry(PlanSource):
    """One priority: a whole card source, or one item on it when `item_name` is set."""

    item_name: str | None = Field(default=None, min_length=1, max_length=200)


class PrioritiesIn(BaseModel):
    """The team's whole priority list, highest first."""

    model_config = ConfigDict(extra="forbid")

    entries: list[PriorityEntry] = Field(max_length=MAX_PRIORITIES)


class SourceFlagOut(PlanSource):
    """A member's flag on a source they need items from."""

    rsn: str
    is_mine: bool
    flagged_at: datetime


class TeamPlanOut(BaseModel):
    """A team's priority list and its members' source flags."""

    priorities: list[PriorityEntry]
    flags: list[SourceFlagOut]
    can_edit_priorities: bool

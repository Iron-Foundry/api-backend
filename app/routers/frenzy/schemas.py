from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ._feed import WEBHOOK_PATTERN
from ._template_cards import card_item_problem
from ._wom_metrics import GROUP_MAX, GROUP_SEPARATOR

# Discord allows 4000 display characters in one Components V2 message.
RULES_MAX_LENGTH = 3800

BoardSection = Literal["Activities", "Milestones", "Multipliers", "Charts"]
IconUrl = Annotated[str, Field(min_length=1, max_length=500)]


class TemplateBody(BaseModel):
    name: str
    description: str | None = None
    points_per_ehb: float | None = Field(default=None, gt=0, le=100_000)
    tiers: dict[str, Any] = {}
    activities: list[Any] = []
    milestones: dict[str, Any] = {}
    multipliers: list[Any] = []
    section_icons: dict[BoardSection, IconUrl] = {}

    def stored_section_icons(self) -> dict[str, str]:
        """The section icons as the template row stores them."""
        return {str(section): url for section, url in self.section_icons.items()}

    @model_validator(mode="after")
    def names_are_unique(self) -> TemplateBody:
        """Refuse an activity or milestone name that appears twice, case ignored.

        Each boss of a group such as `Callisto / Artio` counts as its own name, so a
        boss cannot count both alone and in a group. A group holds at most GROUP_MAX.
        """
        entries = [*self.activities, *(m for v in self.milestones.values() for m in v)]
        seen: set[str] = set()
        for entry in entries:
            name = str(entry.get("name", "")) if isinstance(entry, dict) else ""
            parts = [p.strip() for p in name.split(GROUP_SEPARATOR)]
            if len(parts) > GROUP_MAX:
                raise ValueError(f"A group holds at most {GROUP_MAX} bosses.")
            for part in parts:
                if part and part.lower() in seen:
                    raise ValueError(f"The card names {part} more than once.")
                seen.add(part.lower())
        return self

    @model_validator(mode="after")
    def card_items_are_named_once(self) -> TemplateBody:
        """Refuse a card item with no name, or one item twice on a card."""
        if problem := card_item_problem(self.tiers):
            raise ValueError(problem)
        return self


class EventBody(BaseModel):
    name: str
    template_id: int
    wom_comp_id: int | None = None
    leaderboard_metrics: list[str] = []
    trusted_sources: list[str] = []
    starts_at: datetime | None = None
    ends_at: datetime | None = None


class EventPatch(BaseModel):
    name: str | None = None
    signups_open: bool | None = None
    wom_comp_id: int | None = None
    leaderboard_metrics: list[str] | None = None
    trusted_sources: list[str] | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    rules: str | None = Field(default=None, max_length=RULES_MAX_LENGTH)
    feed_webhook_url: str | None = Field(
        default=None,
        max_length=300,
        pattern=f"(?:{WEBHOOK_PATTERN})|^$",
        description="A Discord webhook address for the submission feed. Empty clears it.",
    )


class SubmissionBody(BaseModel):
    discord_user_id: int
    player_rsn: str
    source: str
    submission_type: str
    payload: dict[str, Any]
    submitted_at: datetime | None = None


class SubmissionPatch(BaseModel):
    """A review decision. `tier`, `source_name` and `item_name` together move an
    item submission to that card item; all three or none.
    """

    model_config = ConfigDict(extra="forbid")

    status: str
    review_notes: str | None = None
    tier: str | None = Field(default=None, max_length=100)
    source_name: str | None = Field(default=None, max_length=100)
    item_name: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def _all_or_no_entry_fields(self) -> SubmissionPatch:
        named = [v is not None for v in (self.tier, self.source_name, self.item_name)]
        if any(named) and not all(named):
            raise ValueError("Name the tier, the source and the item together.")
        return self

    def entry(self) -> dict[str, str] | None:
        """The card item the submission moves to, or None to keep its own."""
        if self.tier is None or self.source_name is None or self.item_name is None:
            return None
        return {
            "tier": self.tier,
            "source_name": self.source_name,
            "item_name": self.item_name,
        }


class SubmissionCredit(BaseModel):
    """The signup a submission is credited to."""

    model_config = ConfigDict(extra="forbid")

    signup_id: int


class TeamBody(BaseModel):
    name: str
    slug: str
    icon_url: str | None = None
    sort_order: int = 0


class TeamPatch(BaseModel):
    name: str | None = None
    icon_url: str | None = None
    sort_order: int | None = None
    item_progress: dict[str, Any] | None = None
    activity_progress: dict[str, Any] | None = None
    milestone_progress: dict[str, Any] | None = None

"""The wire shapes of a player's own frenzy submissions."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

MAX_PROOFS = 5


class MySubmissionBody(BaseModel):
    """One card entry a player claims for their team, with at least one proof image.

    An item names `tier`, `source_name` and `item_name`, with `quantity` and an
    optional `kc`. An activity or a milestone names `name` and `value`.
    """

    model_config = ConfigDict(extra="forbid")

    submission_type: Literal["item", "activity", "milestone"]
    tier: str | None = Field(default=None, max_length=100)
    source_name: str | None = Field(default=None, max_length=100)
    item_name: str | None = Field(default=None, max_length=100)
    quantity: int = Field(default=1, ge=1, le=10_000)
    kc: int | None = Field(default=None, ge=0, le=10_000_000)
    name: str | None = Field(default=None, max_length=100)
    value: int | None = Field(default=None, ge=0, le=1_000_000_000)
    proof_asset_ids: list[UUID] = Field(min_length=1, max_length=MAX_PROOFS)

    def payload(self) -> dict[str, Any]:
        """The stored payload, in the shape scoring reads."""
        if self.submission_type == "item":
            item = {
                "tier": self.tier,
                "source_name": self.source_name,
                "item_name": self.item_name,
                "quantity": self.quantity,
            }
            return item if self.kc is None else {**item, "kc": self.kc}
        return {"name": self.name, "value": self.value}


class MySubmissionOut(BaseModel):
    """One of the player's own submissions, as the team page shows it."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    team_id: int
    source: str
    submission_type: str
    payload: dict[str, Any]
    proof_urls: list[str]
    status: Literal["pending", "approved", "rejected"]
    auto_approved: bool
    review_notes: str | None
    submitted_at: datetime

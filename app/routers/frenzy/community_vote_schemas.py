"""The wire shapes of the frenzy Community Votes."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.db.models.frenzy_votes import VoteCategory


class _Wire(BaseModel):
    model_config = ConfigDict(extra="forbid")


class VoteBody(_Wire):
    rsn: str = Field(min_length=1, max_length=12, description="The player voted for.")


class VoteCountOut(_Wire):
    rsn: str
    votes: int


class CategoryVotesOut(_Wire):
    category: VoteCategory
    counts: list[VoteCountOut] = Field(
        description="The most votes first, then by name."
    )


class CommunityVotesOut(_Wire):
    categories: list[CategoryVotesOut]
    voter_rsn: str | None = Field(
        description="The caller's name in the event; null when not logged in or not signed up."
    )
    mine: dict[VoteCategory, str] = Field(
        description="The caller's own vote a category."
    )

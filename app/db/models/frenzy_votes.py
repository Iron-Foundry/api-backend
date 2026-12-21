from __future__ import annotations

from datetime import datetime
from typing import Literal, get_args

from sqlalchemy import (
    TIMESTAMP,
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base

# The operator's four Community Votes categories, by their stored key.
VoteCategory = Literal[
    "luckiest_spoon", "rate_champion", "hardest_grinder", "best_vibe"
]
VOTE_CATEGORIES: tuple[VoteCategory, ...] = get_args(VoteCategory)


class FrenzyVote(Base):
    """One signup's Community Votes vote in one category of an event.

    A voter holds one vote a category, moved in place, so the row is unique on the
    event, the category and the voter.
    """

    __tablename__ = "frenzy_votes"
    __table_args__ = (
        UniqueConstraint(
            "event_id", "category", "voter_discord_id", name="uq_frenzy_vote"
        ),
        CheckConstraint(
            "category IN ('luckiest_spoon', 'rate_champion', 'hardest_grinder', "
            "'best_vibe')",
            name="ck_frenzy_vote_category",
        ),
        Index("ix_frenzy_votes_event_category", "event_id", "category"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("frenzy_events.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(Text, nullable=False)
    voter_discord_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    nominee_rsn: Mapped[str] = mapped_column(Text, nullable=False)
    voted_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=func.now()
    )

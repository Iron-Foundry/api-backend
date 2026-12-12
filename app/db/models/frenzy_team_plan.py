"""A frenzy team's plan: the captain's priority list and the members' source flags."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import TIMESTAMP, BigInteger, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class FrenzyTeamPriority(Base):
    """One entry of a team's priority list: a card source, or one item on it."""

    __tablename__ = "frenzy_team_priorities"

    team_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("frenzy_teams.id", ondelete="CASCADE"),
        primary_key=True,
    )
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    tier: Mapped[str] = mapped_column(Text, nullable=False)
    source_name: Mapped[str] = mapped_column(Text, nullable=False)
    item_name: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )


class FrenzySourceFlag(Base):
    """A team member's flag on a card source they need items from."""

    __tablename__ = "frenzy_source_flags"

    team_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("frenzy_teams.id", ondelete="CASCADE"),
        primary_key=True,
    )
    discord_user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tier: Mapped[str] = mapped_column(Text, primary_key=True)
    source_name: Mapped[str] = mapped_column(Text, primary_key=True)
    flagged_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )

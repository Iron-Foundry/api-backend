"""The Discord objects discord-server made for a frenzy event and its teams.

A row exists only while the event is provisioned. Every id is the bot's report:
api-backend never creates a Discord object itself.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import TIMESTAMP, BigInteger, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class FrenzyDiscordEvent(Base):
    __tablename__ = "frenzy_discord_events"

    event_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("frenzy_events.id", ondelete="CASCADE"),
        primary_key=True,
    )
    category_id: Mapped[int | None] = mapped_column(BigInteger)
    rules_channel_id: Mapped[int | None] = mapped_column(BigInteger)
    standings_channel_id: Mapped[int | None] = mapped_column(BigInteger)
    announcements_channel_id: Mapped[int | None] = mapped_column(BigInteger)
    rules_message_id: Mapped[int | None] = mapped_column(BigInteger)
    standings_message_id: Mapped[int | None] = mapped_column(BigInteger)
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )


class FrenzyDiscordTeam(Base):
    __tablename__ = "frenzy_discord_teams"

    team_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("frenzy_teams.id", ondelete="CASCADE"),
        primary_key=True,
    )
    role_id: Mapped[int | None] = mapped_column(BigInteger)
    category_id: Mapped[int | None] = mapped_column(BigInteger)
    general_channel_id: Mapped[int | None] = mapped_column(BigInteger)
    planning_channel_id: Mapped[int | None] = mapped_column(BigInteger)
    drops_channel_id: Mapped[int | None] = mapped_column(BigInteger)
    voice_channel_ids: Mapped[list[int]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )

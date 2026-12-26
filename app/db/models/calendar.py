from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import TIMESTAMP, BigInteger, ForeignKey, Index, Integer, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class DiscordEvent(Base):
    """A scheduled event of the Discord server, as the bot last reported it."""

    __tablename__ = "discord_events"
    __table_args__ = (Index("ix_discord_events_starts_at", "starts_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    starts_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )
    ends_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    location: Mapped[str | None] = mapped_column(Text)
    channel_id: Mapped[int | None] = mapped_column(BigInteger)
    channel_name: Mapped[str | None] = mapped_column(Text)
    host_name: Mapped[str | None] = mapped_column(Text)
    # Discord names the bot as the creator of an event that staff make on the site.
    site_host_name: Mapped[str | None] = mapped_column(Text)
    interested: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    interested_names: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    image_url: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text, nullable=False)


class CalendarBanner(Base):
    """The uploaded banner of a competition, a PVM Frenzy or a Tile Race."""

    __tablename__ = "calendar_banners"

    kind: Mapped[str] = mapped_column(Text, primary_key=True)
    event_id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=False
    )
    asset_id: Mapped[UUID] = mapped_column(
        ForeignKey("assets.id", ondelete="CASCADE"), nullable=False
    )
    # The cover Discord made of this banner. Null until the bot has set it.
    discord_image_url: Mapped[str | None] = mapped_column(Text)

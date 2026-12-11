from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import TIMESTAMP, Index, Integer, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class ClansocketAccount(Base):
    """The newest RSN a ClanSocket `identity` event or frame `member` names for one account hash."""

    __tablename__ = "clansocket_accounts"
    __table_args__ = (
        Index("ix_clansocket_accounts_rsn_lower", func.lower(text("rsn"))),
    )

    account_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    rsn: Mapped[str] = mapped_column(Text, nullable=False)
    seen_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)


class ClansocketHeldLoot(Base):
    """A card-matching loot event from an account hash with no RSN yet.

    It waits for that hash's `identity` event, then scores as if it came then.
    """

    __tablename__ = "clansocket_held_loot"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_hash: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    frame_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    loot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, index=True
    )


class ClansocketDelivery(Base):
    """One OSRSClans delivery id that was taken, so a retried batch is taken once."""

    __tablename__ = "clansocket_deliveries"

    delivery_id: Mapped[str] = mapped_column(Text, primary_key=True)
    received_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, index=True
    )

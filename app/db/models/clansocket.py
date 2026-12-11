from __future__ import annotations

from datetime import datetime

from sqlalchemy import TIMESTAMP, Index, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class ClansocketAccount(Base):
    """The newest RSN a ClanSocket `identity` event names for one account hash."""

    __tablename__ = "clansocket_accounts"
    __table_args__ = (
        Index("ix_clansocket_accounts_rsn_lower", func.lower(text("rsn"))),
    )

    account_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    rsn: Mapped[str] = mapped_column(Text, nullable=False)
    seen_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)


class ClansocketDelivery(Base):
    """One OSRSClans delivery id that was taken, so a retried batch is taken once."""

    __tablename__ = "clansocket_deliveries"

    delivery_id: Mapped[str] = mapped_column(Text, primary_key=True)
    received_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, index=True
    )

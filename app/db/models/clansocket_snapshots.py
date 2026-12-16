from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import TIMESTAMP, Integer, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class ClansocketSnapshot(Base):
    """The newest collection log or combat achievement snapshot of one account hash."""

    __tablename__ = "clansocket_snapshots"

    account_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    kind: Mapped[str] = mapped_column(Text, primary_key=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )


class CombatAchievementTask(Base):
    """One combat achievement task of the game, from the ClanSocket catalog frame."""

    __tablename__ = "combat_achievement_tasks"

    task_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    tier: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    boss_name: Mapped[str] = mapped_column(Text, nullable=False)

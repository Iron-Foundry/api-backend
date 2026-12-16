"""One row per Wise Old Man metric: its kind, its WOM display name and the aliases that find it."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import TIMESTAMP, Index, Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class WomMetricName(Base):
    __tablename__ = "wom_metric_names"
    __table_args__ = (
        Index("ix_wom_metric_names_aliases", "aliases", postgresql_using="gin"),
    )

    metric: Mapped[str] = mapped_column(Text, primary_key=True)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    aliases: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default="{}"
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )

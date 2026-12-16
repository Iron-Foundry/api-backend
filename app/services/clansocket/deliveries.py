"""The once-only claim of a ClanSocket delivery id."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ClansocketDelivery

# OSRSClans sends a failed batch again after 1, 5 and 30 minutes, then drops it.
DELIVERY_KEEP = timedelta(days=1)


async def claim_delivery(
    session: AsyncSession, delivery_id: str, now: datetime
) -> bool:
    """True when this delivery id is new; the claim also drops ids past the window."""
    claim = (
        insert(ClansocketDelivery)
        .values(delivery_id=delivery_id, received_at=now)
        .on_conflict_do_nothing()
        .returning(ClansocketDelivery.delivery_id)
    )
    claimed = (await session.execute(claim)).scalar_one_or_none()
    await session.execute(
        delete(ClansocketDelivery).where(
            ClansocketDelivery.received_at < now - DELIVERY_KEEP
        )
    )
    return claimed is not None

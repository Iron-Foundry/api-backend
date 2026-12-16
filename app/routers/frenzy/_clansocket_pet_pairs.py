"""One pet drop that a loot frame and a pet frame both report scores once.

A player can get the same pet more than once, so a frame pairs with one earlier
unpaired frame of the other kind, never with every earlier one.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzySubmission

from ._clansocket_submissions import CLANSOCKET_SOURCE

PairKey = tuple[int, int, str]


def _key(sub: FrenzySubmission) -> PairKey:
    name = str((sub.payload or {}).get("item_name", "")).lower()
    return sub.event_id, sub.discord_user_id, name


def _is_pet(sub: FrenzySubmission) -> bool:
    return bool((sub.payload or {}).get("pet"))


def _is_paired(sub: FrenzySubmission) -> bool:
    return bool((sub.payload or {}).get("paired"))


class PetPairs:
    """The ClanSocket submissions a new frame can pair with, kept current per batch."""

    def __init__(self, stored: Iterable[FrenzySubmission]) -> None:
        self._open = [s for s in stored if not _is_paired(s)]

    def _partner(self, sub: FrenzySubmission) -> FrenzySubmission | None:
        key, pet = _key(sub), _is_pet(sub)
        return next(
            (o for o in self._open if _key(o) == key and _is_pet(o) != pet), None
        )

    def unpaired(self, made: Sequence[FrenzySubmission]) -> list[FrenzySubmission]:
        """The new submissions that score; each paired one marks its partner."""
        kept: list[FrenzySubmission] = []
        for sub in made:
            partner = self._partner(sub)
            if partner is None:
                self._open.append(sub)
                kept.append(sub)
                continue
            self._open.remove(partner)
            partner.payload = {**(partner.payload or {}), "paired": True}
            logger.info(
                "ClanSocket {} of {} for {} pairs with submission {}, not scored",
                "pet frame" if _is_pet(sub) else "loot frame",
                _key(sub)[2],
                sub.player_rsn,
                partner.id,
            )
        return kept


async def pet_pairs(
    session: AsyncSession,
    event_ids: set[int],
    user_ids: set[int],
    item_names: set[str],
) -> PetPairs:
    """The pairs state from the stored ClanSocket submissions of these players."""
    if not (event_ids and user_ids and item_names):
        return PetPairs([])
    item_name = FrenzySubmission.payload["item_name"].astext
    rows = await session.execute(
        select(FrenzySubmission)
        .where(
            FrenzySubmission.source == CLANSOCKET_SOURCE,
            FrenzySubmission.event_id.in_(event_ids),
            FrenzySubmission.discord_user_id.in_(user_ids),
            func.lower(item_name).in_({n.lower() for n in item_names}),
        )
        .order_by(FrenzySubmission.submitted_at, FrenzySubmission.id)
    )
    return PetPairs(rows.scalars())

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from loguru import logger
from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import FrenzySubmission, FrenzyTeam

from ._clansocket_accounts import claim_delivery, note_identities, rsns_by_hash
from ._clansocket_batch import ClansocketBatch
from ._clansocket_held import LootDrop, hold_unnamed, release_named
from ._clansocket_pet_pairs import PetPairs, pet_pairs
from ._clansocket_pets import frame_loot
from ._clansocket_proven import name_unknown_hashes
from ._clansocket_signups import team_signups
from ._clansocket_submissions import (
    TeamSignup,
    drop_submissions,
    is_in_event_window,
    loot_line,
)
from ._progress import _recompute_team_progress
from ._signup_renames import rename_signups

INTAKE_LOCK_KEY = 7_301_001


async def _pairs_for(
    session: AsyncSession,
    signups: dict[str, list[TeamSignup]],
    drops: Sequence[LootDrop],
) -> PetPairs:
    team = [s for group in signups.values() for s in group]
    return await pet_pairs(
        session,
        {s.event_id for s in team},
        {s.discord_user_id for s in team},
        {item.name for d in drops for item in d.loot.items},
    )


async def _recompute_teams(session: AsyncSession, team_ids: set[int]) -> None:
    if not team_ids:
        return
    await session.flush()
    teams = await session.execute(select(FrenzyTeam).where(FrenzyTeam.id.in_(team_ids)))
    for team in teams.scalars():
        await _recompute_team_progress(session, team)


def _loot_drops(frames: Sequence[ClanSocketEventFrame]) -> list[LootDrop]:
    drops: list[LootDrop] = []
    for f in frames:
        if not f.account_hash:
            continue
        loot = frame_loot(f.data, f.id)
        if loot is not None:
            drops.append(LootDrop(f.account_hash, loot, f.id, f.received_at))
    return drops


async def _loot_submissions(
    session: AsyncSession, drops: Sequence[LootDrop], now: datetime
) -> list[FrenzySubmission]:
    if not drops:
        return []
    rsns = await rsns_by_hash(session, {d.account_hash for d in drops})
    unnamed = [d for d in drops if d.account_hash not in rsns]
    held = await hold_unnamed(session, unnamed, now)
    if held:
        logger.info("Held {} ClanSocket card drops until an identity names them", held)
    signups = await team_signups(session, set(rsns.values()))
    pairs = await _pairs_for(session, signups, drops)
    submissions: list[FrenzySubmission] = []
    for drop in drops:
        rsn = rsns.get(drop.account_hash)
        for signup in signups.get(rsn.lower(), []) if rsn else []:
            in_window = is_in_event_window(signup, drop.received_at)
            made = (
                pairs.unpaired(
                    drop_submissions(
                        signup, drop.loot, drop.frame_id, drop.received_at, now
                    )
                )
                if in_window
                else []
            )
            line = loot_line(signup, drop.loot, drop.frame_id, len(made), in_window)
            logger.info("{}", line)
            submissions += made
    return submissions


@dataclass(frozen=True)
class TakenBatch:
    """The submissions one batch stored."""

    submissions: tuple[FrenzySubmission, ...]

    @property
    def event_ids(self) -> frozenset[int]:
        return frozenset(s.event_id for s in self.submissions)


async def take_batch(
    session: AsyncSession,
    delivery_id: str,
    batch: ClansocketBatch,
    now: datetime,
) -> TakenBatch | None:
    """Store a batch's frenzy submissions; None when the delivery was taken before."""
    # Two gunicorn workers can take batches at once. Without the lock, the pet
    # pairing of one batch misses the other batch's uncommitted submissions.
    await session.execute(select(func.pg_advisory_xact_lock(INTAKE_LOCK_KEY)))
    if not await claim_delivery(session, delivery_id, now):
        return None
    await rename_signups(session, await note_identities(session, batch))
    loot = _loot_drops(batch.frames)
    await name_unknown_hashes(session, {d.account_hash for d in loot}, now)
    drops = await release_named(session) + loot
    submissions = await _loot_submissions(session, drops, now)
    session.add_all(submissions)
    await _recompute_teams(
        session, {s.team_id for s in submissions if s.status == "approved"}
    )
    return TakenBatch(tuple(submissions))

"""The clan state ClanSocket frames carry, kept in Valkey: member ranks, the rank
order and league worlds.

A `chat` frame names no rank and no world type. The latest `clan_roster` gives
each member's rank title, the latest `clan_titles_snapshot` gives each title's
numeric rank, and an `identity` frame tells whether its world is a league
(`SEASONAL`) world.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from osrsclans.models.clan_roster_event import ClanRosterEvent
from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame
from osrsclans.models.clan_titles_snapshot_event import ClanTitlesSnapshotEvent
from osrsclans.models.identity_event import IdentityEvent
from valkey.asyncio import Valkey

from app.services.valkey_io import resolve

RANKS_KEY = "foundry:clansocket:ranks"
TITLE_RANKS_KEY = "foundry:clansocket:title_ranks"
LEAGUE_WORLD_KEY = "foundry:clansocket:league_world:{world}"
LEAGUE_WORLD_TTL = 7 * 24 * 3600
SEASONAL = "SEASONAL"


def name_key(rsn: str) -> str:
    """The lookup form of an RSN: the game's non-breaking space as a space, any case."""
    return rsn.replace("\xa0", " ").strip().casefold()


def roster_ranks(roster: ClanRosterEvent) -> dict[str, str]:
    return {name_key(member.name): member.rank for member in roster.members}


def title_ranks(titles: ClanTitlesSnapshotEvent) -> dict[str, int]:
    """Each rank title mapped to its numeric rank; a higher number ranks higher."""
    return {entry.title: entry.rank for entry in titles.titles}


async def _replace_hash(valkey: Valkey, key: str, values: Mapping[str, object]) -> None:
    async with valkey.pipeline(transaction=True) as pipe:
        pipe.delete(key)
        if values:
            pipe.hset(key, mapping=dict(values))
        await pipe.execute()


async def _note_world(valkey: Valkey, identity: IdentityEvent) -> None:
    key = LEAGUE_WORLD_KEY.format(world=identity.world)
    if SEASONAL in identity.world_types:
        await valkey.set(key, "1", ex=LEAGUE_WORLD_TTL)
    else:
        await valkey.delete(key)


async def note_clan_state(
    valkey: Valkey, frames: Sequence[ClanSocketEventFrame]
) -> None:
    """Store the newest roster's ranks, the rank order and each world type."""
    rosters = [f.data for f in frames if isinstance(f.data, ClanRosterEvent)]
    if rosters:
        await _replace_hash(valkey, RANKS_KEY, roster_ranks(rosters[-1]))
    titles = [f.data for f in frames if isinstance(f.data, ClanTitlesSnapshotEvent)]
    if titles:
        await _replace_hash(valkey, TITLE_RANKS_KEY, title_ranks(titles[-1]))
    for frame in frames:
        if isinstance(frame.data, IdentityEvent):
            await _note_world(valkey, frame.data)


async def rank_of(valkey: Valkey, rsn: str) -> str:
    """The member's rank title from the latest roster; empty when the roster lacks them."""
    rank = await resolve(valkey.hget(RANKS_KEY, name_key(rsn)))
    return rank.decode() if isinstance(rank, bytes) else (rank or "")


async def is_league_world(valkey: Valkey, world: int) -> bool:
    return bool(await valkey.exists(LEAGUE_WORLD_KEY.format(world=world)))

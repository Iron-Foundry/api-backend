"""The clan state ClanSocket frames carry, kept in Valkey: member ranks and league worlds.

A `chat` frame names no rank and no world type. The latest `clan_roster` gives
each member's rank, and an `identity` frame tells whether its world is a league
(`SEASONAL`) world.
"""

from __future__ import annotations

from collections.abc import Sequence

from osrsclans.models.clan_roster_event import ClanRosterEvent
from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame
from osrsclans.models.identity_event import IdentityEvent
from valkey.asyncio import Valkey

from app.services.valkey_io import resolve

RANKS_KEY = "foundry:clansocket:ranks"
LEAGUE_WORLD_KEY = "foundry:clansocket:league_world:{world}"
LEAGUE_WORLD_TTL = 7 * 24 * 3600
SEASONAL = "SEASONAL"


def name_key(rsn: str) -> str:
    """The lookup form of an RSN: the game's non-breaking space as a space, any case."""
    return rsn.replace("\xa0", " ").strip().casefold()


def roster_ranks(roster: ClanRosterEvent) -> dict[str, str]:
    return {name_key(member.name): member.rank for member in roster.members}


async def _replace_ranks(valkey: Valkey, ranks: dict[str, str]) -> None:
    async with valkey.pipeline(transaction=True) as pipe:
        pipe.delete(RANKS_KEY)
        if ranks:
            pipe.hset(RANKS_KEY, mapping=ranks)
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
    """Store the newest roster's ranks and each identity's world type."""
    rosters = [f.data for f in frames if isinstance(f.data, ClanRosterEvent)]
    if rosters:
        await _replace_ranks(valkey, roster_ranks(rosters[-1]))
    for frame in frames:
        if isinstance(frame.data, IdentityEvent):
            await _note_world(valkey, frame.data)


async def rank_of(valkey: Valkey, rsn: str) -> str:
    """The member's rank title from the latest roster; empty when the roster lacks them."""
    rank = await resolve(valkey.hget(RANKS_KEY, name_key(rsn)))
    return rank.decode() if isinstance(rank, bytes) else (rank or "")


async def is_league_world(valkey: Valkey, world: int) -> bool:
    return bool(await valkey.exists(LEAGUE_WORLD_KEY.format(world=world)))

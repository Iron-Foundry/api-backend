"""The OSRSClans 3D model addresses of the player cards: one per boss card, one per rank's gear.

A boss card takes its NPC's idle animation, or the NPC at rest when OSRSClans lists no
animation for it. OSRSClans has no bulk route for model files, so the lookup reads one
listing per NPC; the service keeps the result for a day.
"""

from __future__ import annotations

import urllib.parse
from collections.abc import Sequence

from loguru import logger
from osrsclans import AsyncClient
from osrsclans.models import (
    ItemOut,
    ListedKind,
    ModelDetailOut,
    ModelFilePart,
    NameMatchesItemOut,
    NameMatchesNpcOut,
    NpcOut,
)
from valkey.asyncio import Valkey

from app.services.osrsclans.client import (
    OSRSCLANS_URL,
    OsrsClansNotFoundError,
    guarded_call,
)

from .gear import IDLE_WORDS, NPC_OF, RANK_GEAR

OUTFIT_URL = f"{OSRSCLANS_URL}/api/v1/osrs/outfits/0.glb"


def npc_rank(npc: NpcOut) -> tuple[bool, int, int]:
    """Sort key: an NPC with Attack first, then the highest combat level, then the largest."""
    actions = npc.actions or []
    return ("Attack" not in actions, -(npc.combat_level or 0), -(npc.size or 0))


def idle_sequence(detail: ModelDetailOut) -> int | None:
    """The NPC's idle animation, else its first animation that is not a walk."""
    names = [(a, (a.name or "").lower()) for a in detail.animations]
    named = [a for a, name in names if any(w in name for w in IDLE_WORDS)]
    rest = [a for a, name in names if "walk" not in name]
    chosen = named or rest
    return chosen[0].id if chosen else None


def game_file(detail: ModelDetailOut, sequence: int | None) -> str | None:
    """The address of the NPC's game model playing `sequence`, None for at rest."""
    for file in detail.files:
        if file.part == ModelFilePart.GAME and file.sequence_id == sequence:
            return file.address
    return None


async def _listing(valkey: Valkey, npc: int) -> ModelDetailOut | None:
    async def call(api: AsyncClient) -> ModelDetailOut:
        return await api.list_model_files(ListedKind.NPCS, npc)

    try:
        detail, _ = await guarded_call(valkey, f"frenzy:cards:npc-models:{npc}", call)
    except OsrsClansNotFoundError:
        return None
    return detail


async def _model_of(valkey: Valkey, candidates: list[NpcOut]) -> str | None:
    details: list[ModelDetailOut] = []
    for npc in candidates:
        detail = await _listing(valkey, npc.id)
        if detail is None:
            continue
        sequence = idle_sequence(detail)
        if sequence is not None and (address := game_file(detail, sequence)):
            return address
        details.append(detail)
    return next((a for d in details if (a := game_file(d, None))), None)


async def boss_models(valkey: Valkey, cards: Sequence[str]) -> dict[str, str | None]:
    """Each boss card's model address, None for a card no NPC model stands for."""
    names = {card: NPC_OF.get(card, card) for card in cards}
    asked = sorted(set(names.values()))

    async def call(api: AsyncClient) -> dict[str, NameMatchesNpcOut]:
        return await api.lookup_npcs_by_name(asked)

    # Calls with one key share one answer, so the key holds the names asked.
    key = f"frenzy:cards:npc-lookup:{'|'.join(asked)}"
    found, _ = await guarded_call(valkey, key, call)
    out: dict[str, str | None] = {}
    for card, name in names.items():
        matches = found[name].matches if name in found else []
        exact = [m for m in matches if (m.name or "").lower() == name.lower()]
        out[card] = await _model_of(valkey, sorted(exact, key=npc_rank))
    logger.info(
        "frenzy player cards: {} of {} boss cards have a model",
        sum(1 for v in out.values() if v),
        len(out),
    )
    return out


def worn_id(matches: list[ItemOut], name: str) -> int | None:
    """The id of the item named `name` that a player can wear."""
    worn = [m for m in matches if (m.name or "").lower() == name.lower()]
    return next((m.id for m in worn if m.equip_slot is not None), None)


async def gear_models(valkey: Valkey) -> dict[str, str]:
    """Each rank's gear model address: the player in that gear, playing its stand stance."""
    pieces = sorted({item for _, items in RANK_GEAR.values() for item in items})

    async def call(api: AsyncClient) -> dict[str, NameMatchesItemOut]:
        return await api.lookup_items_by_name(pieces)

    found, _ = await guarded_call(valkey, "frenzy:cards:gear-lookup", call)
    out: dict[str, str] = {}
    for rank, (animation, items) in RANK_GEAR.items():
        worn = [worn_id(found[i].matches, i) for i in items if i in found]
        ids = [i for i in worn if i is not None]
        query = urllib.parse.urlencode(
            {"item": ids, "animation": animation}, doseq=True
        )
        out[rank] = f"{OUTFIT_URL}?{query}"
    return out

"""A ClanSocket `pet_drop` read as a loot event of one item, so it scores like loot.

The game gives a pet outside the loot of its source, so no `loot` frame names it.
"""

from __future__ import annotations

from loguru import logger
from osrsclans.models.event_item import EventItem
from osrsclans.models.loot_event import LootEvent
from osrsclans.models.pet_drop_event import PetDropEvent

PET_SOURCE_TYPE = "FOUNDRY_PET_DROP"


def _text_or_none(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _pet_loot(pet: PetDropEvent, frame_id: str | None) -> LootEvent | None:
    name = _text_or_none(pet.pet_name)
    if name is None:
        logger.warning("ClanSocket pet frame {} names no pet, not scored", frame_id)
        return None
    item_id = pet.pet_item_id if isinstance(pet.pet_item_id, int) else 0
    item = EventItem(id=item_id, name=name, price=0, qty=1, slot=0)
    return LootEvent(
        items=[item],
        source_level=0,
        source_type=PET_SOURCE_TYPE,
        type_="loot",
        source=_text_or_none(pet.source_name),
    )


def frame_loot(data: object, frame_id: str | None) -> LootEvent | None:
    """The loot a frame's event carries: its loot, or its pet as one item, else None."""
    if isinstance(data, LootEvent):
        return data
    if isinstance(data, PetDropEvent):
        return _pet_loot(data, frame_id)
    return None

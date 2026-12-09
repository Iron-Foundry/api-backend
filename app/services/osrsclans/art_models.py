"""The NPC and sprite shapes that the OSRSClans API answers with, and each image link."""

from __future__ import annotations

from pydantic import Field, RootModel, computed_field

from app.services.osrsclans.image_asks import ImageAsk
from app.services.osrsclans.images import osrs_image_url
from app.services.osrsclans.wire_model import OsrsClansModel


class OsrsNpc(OsrsClansModel):
    """One NPC definition. Some ids have no still, and their image answers 404."""

    id: int
    name: str
    combat_level: int | None = None

    @computed_field
    @property
    def image_url(self) -> str:
        return osrs_image_url(ImageAsk("npcs", self.id))


class SpriteFrame(OsrsClansModel):
    """One frame of a sprite. Most sprites have one."""

    frame: int
    width: int
    height: int
    empty: bool = False


class OsrsSprite(OsrsClansModel):
    """One sprite of the game interface, such as a skill icon."""

    id: int
    name: str
    category: str | None = None
    frames: list[SpriteFrame] = Field(default_factory=list)

    @computed_field
    @property
    def image_url(self) -> str:
        return osrs_image_url(ImageAsk("sprites", self.id))


class OsrsNpcPage(OsrsClansModel):
    items: list[OsrsNpc]
    total: int
    limit: int
    offset: int


class OsrsSpritePage(OsrsClansModel):
    items: list[OsrsSprite]
    total: int
    limit: int
    offset: int


class SpriteCategory(OsrsClansModel):
    """A sprite category and its sprite count. Null groups the uncategorised."""

    category: str | None
    sprites: int


class SpriteCategories(RootModel[list[SpriteCategory]]):
    """Every sprite category."""

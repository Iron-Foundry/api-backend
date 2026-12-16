from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ClanChatLine:
    """One clan chat line from a ClanSocket `chat` frame, as the broadcast handlers read it.

    The sender of a clan broadcast is the clan name. ClanSocket sends the text
    without the game's formatting tags.
    """

    sender: str
    message: str
    rank: str = ""
    is_league_world: bool = False

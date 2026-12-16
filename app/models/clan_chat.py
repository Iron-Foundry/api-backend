from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ClanChatLine:
    """One clan chat line from a ClanSocket `chat` frame, as the broadcast handlers read it.

    The sender of a clan broadcast is the clan name. ClanSocket sends the text
    with the game's variable tags, such as `<int_0=2354717>`; the message holds
    it with those tags resolved.
    """

    sender: str
    message: str
    rank: str = ""
    is_league_world: bool = False

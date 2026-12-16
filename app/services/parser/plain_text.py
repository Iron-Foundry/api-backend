"""The plain text of a clan chat line, the same from TrackScape and from ClanSocket.

TrackScape sends the game's text with its tags. ClanSocket sends it without
formatting tags. The dedupe key hashes this plain form, so one line that comes
from both counts once.
"""

from __future__ import annotations

import re

from .broadcast_template import render_broadcast
from .patterns import strip

_COLOUR_TAG_RE = re.compile(r"</?col(?:=[0-9a-fA-F]*)?>")


def plain_text(message: str) -> str:
    return _COLOUR_TAG_RE.sub("", render_broadcast(strip(message))).strip()

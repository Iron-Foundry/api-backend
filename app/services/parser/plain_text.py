"""The plain text of a clan chat line, without image, achievement or colour tags.

The dedupe key hashes this plain form, so the copies that several members send
of one line count once.
"""

from __future__ import annotations

import re

from .broadcast_template import render_broadcast
from .patterns import strip

_COLOUR_TAG_RE = re.compile(r"</?col(?:=[0-9a-fA-F]*)?>")


def plain_text(message: str) -> str:
    return _COLOUR_TAG_RE.sub("", render_broadcast(strip(message))).strip()

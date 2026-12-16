"""The pinned WOM and RuneLite source files the metric table is built from.

Move `WOM_COMMIT` and `RUNELITE_TAG` with each wom.py upgrade. WOM's repository
has no tags, so it pins to a commit.
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx2

WOM_COMMIT = "2a4c0eb6639d265b287a01907fb68aeb7d57f870"
RUNELITE_TAG = "runelite-parent-1.13.10"

_RAW = "https://raw.githubusercontent.com"
WOM_ENUM_URL = (
    f"{_RAW}/wise-old-man/wise-old-man/{WOM_COMMIT}/server/src/types/metric.enum.ts"
)
WOM_NAMES_URL = f"{_RAW}/wise-old-man/wise-old-man/{WOM_COMMIT}/server/src/utils/shared/metric.utils.ts"
RUNELITE_URL = (
    f"{_RAW}/runelite/runelite/{RUNELITE_TAG}/runelite-client/src/main/java/"
    "net/runelite/client/plugins/chatcommands/ChatCommandsPlugin.java"
)


# The test suite swaps this for a mock transport, so it never reaches GitHub.
_transport: httpx2.AsyncBaseTransport | None = None


@dataclass(frozen=True)
class MetricSources:
    wom_enum: str
    wom_names: str
    runelite: str


async def fetch_sources() -> MetricSources:
    """The three pinned files; raises on any answer that is not 200."""
    async with httpx2.AsyncClient(timeout=30, transport=_transport) as client:
        texts = []
        for url in (WOM_ENUM_URL, WOM_NAMES_URL, RUNELITE_URL):
            answer = await client.get(url)
            answer.raise_for_status()
            texts.append(answer.text)
    return MetricSources(*texts)

"""Read the WOM metric keys and display names from the WOM server source.

`server/src/types/metric.enum.ts` maps each identifier to its key, and
`server/src/utils/shared/metric.utils.ts` maps each identifier to its name.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

KINDS = {"Skill": "skill", "Boss": "boss", "Activity": "activity"}

_ENUM_BLOCK_RE = re.compile(r"export const (\w+) = \{(.*?)\} as const;", re.S)
_ENUM_ENTRY_RE = re.compile(r"(\w+): '([^']+)'")
_NAME_RE = re.compile(r"\[(\w+)\.(\w+)\]: \{ name: (['\"])(.+?)\3")


@dataclass(frozen=True)
class ParsedMetricName:
    metric: str
    kind: str
    display_name: str


def metric_keys(enum_ts: str) -> dict[tuple[str, str], str]:
    """Each (enum, identifier) mapped to its metric key, for skills, bosses and activities."""
    keys: dict[tuple[str, str], str] = {}
    for enum, body in _ENUM_BLOCK_RE.findall(enum_ts):
        if enum in KINDS:
            for identifier, key in _ENUM_ENTRY_RE.findall(body):
                keys[(enum, identifier)] = key
    return keys


def wom_metric_names(enum_ts: str, utils_ts: str) -> list[ParsedMetricName]:
    """Every skill, boss and activity metric with its WOM display name, in WOM's order."""
    keys = metric_keys(enum_ts)
    names: list[ParsedMetricName] = []
    for enum, identifier, _quote, name in _NAME_RE.findall(utils_ts):
        key = keys.get((enum, identifier))
        if key is not None:
            names.append(ParsedMetricName(key, KINDS[enum], name))
    return names

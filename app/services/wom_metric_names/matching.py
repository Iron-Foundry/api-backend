"""Put each RuneLite alias on its WOM metric, and give each metric its own name aliases.

A RuneLite boss target is a hiscore name, so it matches a WOM display name after
both lose case, "The", a team size, "(awakened)", "(Echo)", "Entry Mode" and a
plural "s". "(CM)" reads as "Challenge Mode" and "(HM)" as "Hard Mode". A target with no WOM metric, such
as an agility course, has no row.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .wom_source import ParsedMetricName

_TEAM_SIZE_RE = re.compile(r"\b(?:solo|\d+(?:-\d+)?\+? players?)\b")
_DROPPED_RE = re.compile(r"\b(?:awakened|echo|entry mode)\b")
_TIER_RE = re.compile(r"\(([^)]+)\)$")


@dataclass(frozen=True)
class WomMetricNameRow:
    metric: str
    kind: str
    display_name: str
    aliases: tuple[str, ...]


def name_key(name: str) -> str:
    """The form a hiscore name and a WOM display name share."""
    text = name.lower().replace("(cm)", "challenge mode").replace("(hm)", "hard mode")
    text = _DROPPED_RE.sub(" ", _TEAM_SIZE_RE.sub(" ", text))
    text = re.sub(r"[()]", " ", text)
    text = re.sub(r"^the ", "", " ".join(text.split()))
    return text.rstrip("s")


def skill_key(identifier: str, metrics: set[str]) -> str | None:
    """The WOM skill key of a RuneLite skill identifier: RUNECRAFT is runecrafting."""
    for key in (identifier.lower(), f"{identifier.lower()}ing"):
        if key in metrics:
            return key
    return None


def own_aliases(name: ParsedMetricName) -> set[str]:
    """The metric's key, its display name and, for a clue tier, the tier word."""
    aliases = {name.metric.replace("_", " "), name.display_name.lower()}
    tier = _TIER_RE.search(name.display_name)
    if name.metric.startswith("clue_scrolls_") and tier:
        aliases.add(tier.group(1).lower())
    return aliases


def metric_rows(
    names: list[ParsedMetricName],
    bosses: dict[str, str],
    skills: dict[str, str],
) -> list[WomMetricNameRow]:
    """Each WOM metric with its display name and every alias that finds it."""
    by_name = {name_key(n.display_name): n.metric for n in names if n.kind != "skill"}
    skill_metrics = {n.metric for n in names if n.kind == "skill"}
    found: dict[str, set[str]] = {n.metric: own_aliases(n) for n in names}
    for alias, target in bosses.items():
        if (metric := by_name.get(name_key(target))) is not None:
            found[metric].add(alias)
    for alias, identifier in skills.items():
        if (metric := skill_key(identifier, skill_metrics)) is not None:
            found[metric].add(alias)
    return [
        WomMetricNameRow(
            n.metric, n.kind, n.display_name, tuple(sorted(found[n.metric]))
        )
        for n in names
    ]

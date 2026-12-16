"""Read the boss and skill aliases of the RuneLite Chat Commands plugin source.

`ChatCommandsPlugin.java` holds them as `switch` cases: `longBossName` returns a
hiscore name such as `"Corporeal Beast"`, and `longSkillName` returns
`net.runelite.api.Skill.<ID>.getName()` or `"Overall"`.
"""

from __future__ import annotations

import re

_CASE_RE = re.compile(r'case "([^"]+)":')
_BOSS_RETURN_RE = re.compile(r'return "([^"]+)";')
_SKILL_RETURN_RE = re.compile(
    r'return (?:net\.runelite\.api\.Skill\.(\w+)\.getName\(\)|"(\w+)");'
)


def _method_body(java: str, name: str) -> str:
    start = java.index(f"private static String {name}(")
    return java[start : java.index("\n\t}\n", start)]


def _switch_aliases(body: str, return_re: re.Pattern[str]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    pending: list[str] = []
    for line in body.splitlines():
        if case := _CASE_RE.search(line):
            pending.append(case.group(1).lower())
        elif target := return_re.search(line):
            value = next(group for group in target.groups() if group is not None)
            aliases.update(dict.fromkeys(pending, value))
            pending = []
        elif "return" in line:
            pending = []
    return aliases


def boss_aliases(java: str) -> dict[str, str]:
    """Each lower-case boss alias mapped to the hiscore name it returns."""
    return _switch_aliases(_method_body(java, "longBossName"), _BOSS_RETURN_RE)


def skill_aliases(java: str) -> dict[str, str]:
    """Each lower-case skill alias mapped to its RuneLite skill identifier or `Overall`."""
    return _switch_aliases(_method_body(java, "longSkillName"), _SKILL_RETURN_RE)

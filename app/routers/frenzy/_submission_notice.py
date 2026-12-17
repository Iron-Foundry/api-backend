"""The game chat lines that tell the clan or a player what became of a frenzy submission."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from app.db.models import FrenzySubmission
from app.services.discord_game_lines import CLAN_NAME_BLUE

NOTICE_SENDER = "Frenzy"
# The operator's limit for one game chat line. It sits far below ClanSocket's
# 64 KiB message cap (400 `clansocket_message_too_long`).
LINE_CHARS = 200
_CUT = "..."
# The site's light-mode palette. These read on the parchment chat box and the dark one.
ORANGE = "c95f00"
GREEN = "2f8f37"
AMBER = "a86a00"
RED = "c81e1e"
DARK_RED = "8b0000"
POINT_COLOURS = ((5000, DARK_RED), (1000, ORANGE), (100, CLAN_NAME_BLUE))


def claim_parts(submission_type: str, payload: Mapping[str, Any]) -> tuple[str, str]:
    """The claimed name, and the rest: ` from <source>` for an item, `: <value>` else."""
    name, where = _claim_fields(submission_type, payload)
    return name, (f" from {where}" if submission_type == "item" else f": {where}")


def _claim_fields(submission_type: str, payload: Mapping[str, Any]) -> tuple[str, str]:
    if submission_type == "item":
        source = payload.get("loot_source") or payload.get("source_name") or "a drop"
        return str(payload.get("item_name") or "an item"), str(source)
    return str(payload.get("name") or "an entry"), str(payload.get("value", 0))


def untagged(text: str) -> str:
    """Text with `<` and `>` removed: the plugin draws any game tag it receives."""
    return text.replace("<", "").replace(">", "")


def _cut(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max(0, max_chars - len(_CUT))] + _CUT


def _caps(sizes: Sequence[int], room: int) -> list[int]:
    """Caps that keep each short part whole and share the rest among the long ones."""
    caps = list(sizes)
    left = sorted(range(len(sizes)), key=lambda i: sizes[i])
    while left:
        share = room // len(left)
        if sizes[left[0]] > share:
            for i in left:
                caps[i] = share
            break
        room -= sizes[left.pop(0)]
    return caps


def fit_line(
    build: Callable[[Sequence[str]], str], parts: Sequence[str], limit: int = LINE_CHARS
) -> str:
    """The line `build` makes from `parts`, the parts cut with `...` until it fits `limit`."""
    line = build(parts)
    if len(line) <= limit:
        return line
    room = limit - len(build([""] * len(parts)))
    caps = _caps([len(p) for p in parts], max(0, room))
    return build([_cut(p, cap) for p, cap in zip(parts, caps, strict=True)])


def _coloured(text: str, colour: str) -> str:
    """Text in a game colour tag, which the plugin shows as written."""
    return f"<col={colour}>{text}</col>"


SENDER = _coloured(f"{NOTICE_SENDER}:", ORANGE)


def _point_gain(points: int) -> str:
    text = f"+{points:,} points"
    colour = next((c for floor, c in POINT_COLOURS if points >= floor), None)
    return f" ({_coloured(text, colour) if colour else text})"


def _outcome(sub: FrenzySubmission, review: bool) -> str:
    if sub.status == "approved":
        return _coloured("approved by staff" if review else "auto accepted", GREEN)
    if sub.status == "rejected":
        return _coloured("rejected by staff:", RED) + " "
    return _coloured("held for manual review by staff", AMBER)


def game_message(
    sub: FrenzySubmission, review: bool, team: str, points: int | None = None
) -> str:
    """The game line for a new submission (`review` false) or a staff decision.

    An approved line names the player and the team, in green, because the whole
    clan sees it, and `points`, the team's gain, when given. A rejection carries
    the staff note. The sender and the outcome carry game colour tags, and the
    whole line, tags counted, fits `LINE_CHARS`.
    """
    name, where = _claim_fields(sub.submission_type, sub.payload or {})
    joiner = " from " if sub.submission_type == "item" else ": "
    outcome = _outcome(sub, review)
    named = sub.status == "approved"
    gain = _point_gain(points) if named and points is not None else ""
    note = (sub.review_notes or "") if sub.status == "rejected" else ""

    def build(p: Sequence[str]) -> str:
        who = f"{p[0]} ({_coloured(p[4], GREEN)}) - " if named else ""
        return (
            f"{SENDER} {who}Submission for {p[1]}{joiner}{p[2]} {outcome}{gain}{p[3]}"
        )

    parts = [sub.player_rsn if named else "", name, where, note, team if named else ""]
    return fit_line(build, [untagged(p) for p in parts])

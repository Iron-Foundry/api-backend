from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from osrsclans.models.loot_event import LootEvent

from app.db.models import FrenzySubmission

from ._clansocket_match import CardMatch, card_match
from ._clansocket_pets import PET_SOURCE_TYPE
from ._event_window import is_in_window

CLANSOCKET_SOURCE = "clansocket"


@dataclass(frozen=True, slots=True)
class TeamSignup:
    """A drafted signup of an active event, with what its drops are judged by."""

    event_id: int
    team_id: int
    discord_user_id: int
    rsn: str
    tiers: Mapping[str, Any]
    trusted_sources: list[str]
    starts_at: datetime | None
    ends_at: datetime | None


def is_in_event_window(signup: TeamSignup, at: datetime) -> bool:
    """True when `at` is inside the event's start and end, where they are set."""
    return is_in_window(signup.starts_at, signup.ends_at, at)


def _text_or_none(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _int_or_none(value: object) -> int | None:
    return value if isinstance(value, int) else None


def loot_line(
    signup: TeamSignup,
    loot: LootEvent,
    frame_id: str | None,
    made: int,
    in_window: bool,
) -> str:
    """The log line for a team member's loot frame and the submissions it made."""
    source = _text_or_none(loot.source) or "no source"
    items = ", ".join(f"{item.name} x{item.qty}" for item in loot.items)
    outcome = f"submissions: {made}" if in_window else "outside the window"
    return (
        f"ClanSocket loot {frame_id} from {signup.rsn} at {source}"
        f" in event {signup.event_id}: {items} -> {outcome}"
    )


def _is_auto_approved(signup: TeamSignup, match: CardMatch) -> bool:
    return match.source_checked and CLANSOCKET_SOURCE in signup.trusted_sources


def drop_submissions(
    signup: TeamSignup,
    loot: LootEvent,
    clansocket_event_id: str | None,
    received_at: datetime,
    now: datetime,
) -> list[FrenzySubmission]:
    """One item submission per dropped item that matches a card item."""
    loot_source = _text_or_none(loot.source)
    submissions: list[FrenzySubmission] = []
    for item in loot.items:
        match = card_match(signup.tiers, loot_source, item.name)
        if match is None:
            continue
        approved = _is_auto_approved(signup, match)
        submissions.append(
            FrenzySubmission(
                event_id=signup.event_id,
                team_id=signup.team_id,
                discord_user_id=signup.discord_user_id,
                player_rsn=signup.rsn,
                source=CLANSOCKET_SOURCE,
                submission_type="item",
                payload={
                    "tier": match.tier,
                    "source_name": match.source_name,
                    "item_name": match.item_name,
                    "quantity": item.qty,
                    "item_id": item.id,
                    "loot_source": loot_source,
                    "kc": _int_or_none(loot.kc),
                    "source_checked": match.source_checked,
                    "clansocket_event_id": clansocket_event_id,
                    "pet": loot.source_type == PET_SOURCE_TYPE,
                },
                status="approved" if approved else "pending",
                auto_approved=approved,
                reviewed_at=now if approved else None,
                submitted_at=received_at,
                created_at=now,
            )
        )
    return submissions

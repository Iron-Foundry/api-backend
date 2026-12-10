from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from osrsclans.models.loot_event import LootEvent

from app.db.models import FrenzySubmission

from ._clansocket_match import CardMatch, card_match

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
    if signup.starts_at is not None and at < signup.starts_at:
        return False
    return signup.ends_at is None or at <= signup.ends_at


def _text_or_none(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _int_or_none(value: object) -> int | None:
    return value if isinstance(value, int) else None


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
                },
                status="approved" if approved else "pending",
                auto_approved=approved,
                reviewed_at=now if approved else None,
                submitted_at=received_at,
                created_at=now,
            )
        )
    return submissions

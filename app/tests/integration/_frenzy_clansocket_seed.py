"""Seed rows and a drop for the frenzy ClanSocket intake tests."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import FrenzyEvent, FrenzySignup, FrenzyTeam, FrenzyTemplate
from app.tests._clansocket_shapes import loot_frame
from app.tests._frenzy_card import TIERS

URL = "/frenzy/clansocket/batches"
DROP = loot_frame(
    "Vorkath",
    [
        (21907, "Vorkath's head", 1),
        (12922, "Tanzanite fang", 1),
        (21880, "Wrath rune", 60),
    ],
)
OFF_CARD = loot_frame("Goblin", [(526, "Bones", 1)])


async def seed_team(
    engine: AsyncEngine,
    trusted: list[str],
    player_id: int = 900_001,
    feed: str | None = None,
) -> tuple[int, int]:
    """An active event with one team that holds the signup `Iron Ada`.

    `player_id` is the signup's Discord user. `feed` is the event's feed webhook.
    Returns the event id and the team id.
    """
    now = datetime.now(UTC)
    async with AsyncSession(engine) as session:
        template = FrenzyTemplate(
            name="Seeded", tiers=TIERS, created_at=now, updated_at=now
        )
        session.add(template)
        await session.flush()
        event = FrenzyEvent(
            name="Winter Frenzy",
            template_id=template.id,
            trusted_sources=trusted,
            feed_webhook_url=feed,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        session.add(event)
        await session.flush()
        team = FrenzyTeam(event_id=event.id, name="Anvil", slug="anvil", updated_at=now)
        session.add(team)
        await session.flush()
        session.add(
            FrenzySignup(
                event_id=event.id,
                discord_user_id=player_id,
                rsn="Iron Ada",
                team_id=team.id,
                signed_up_at=now,
            )
        )
        ids = (event.id, team.id)
        await session.commit()
    return ids

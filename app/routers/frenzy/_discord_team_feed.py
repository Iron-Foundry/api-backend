"""The team feed: each team's feed lines, posted by the bot into its drops channel."""

from __future__ import annotations

from typing import Any

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey
from valkey.exceptions import ValkeyError

from ._discord_payload import publish, team_links
from ._feed import feed_messages


def feed_command(event_id: int, channel_id: int, lines: list[str]) -> dict[str, Any]:
    """The command that posts `lines` into one drops channel."""
    return {
        "action": "feed",
        "event_id": str(event_id),
        "channel_id": str(channel_id),
        "messages": feed_messages(lines),
    }


async def publish_team_feeds(
    session: AsyncSession,
    valkey: Valkey,
    event_id: int,
    lines_by_team: dict[int, list[str]],
) -> None:
    """Ask the bot to post each team's lines. A team without a drops channel gets none."""
    links = await team_links(session, list(lines_by_team))
    for team_id, lines in lines_by_team.items():
        link = links.get(team_id)
        if link is None or link.drops_channel_id is None or not lines:
            continue
        # The submission is stored and counted. A lost feed line must not undo it.
        try:
            await publish(valkey, feed_command(event_id, link.drops_channel_id, lines))
        except ValkeyError as exc:
            logger.warning("Frenzy team feed for team {} failed: {}", team_id, exc)

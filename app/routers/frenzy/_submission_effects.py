"""What follows a stored submission change: the feed line, the game chat line, the standings.

An accepted submission is announced to the whole clan in game. One that waits for
review, or a rejection, goes to the player alone, by the account hash ClanSocket
reported for their RSN, or that OSRSClans proved for it. A player with neither
gets no line.
"""

from __future__ import annotations

from collections.abc import Sequence

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from valkey.asyncio import Valkey

from app.db.models import FrenzyEvent, FrenzySubmission, FrenzyTeam, FrenzyTemplate

from ._clansocket_accounts import hash_for_rsn
from ._clansocket_proven import proven_hash_for_rsn
from ._discord_standings import publish_standings
from ._discord_team_feed import publish_team_feeds
from ._feed import feed_line, plain, post_feed
from ._game_lines import broadcast_progress, send_game_line
from ._item_gain import item_gain
from ._submission_notice import claim_parts, game_message

FeedEntry = tuple[str, FrenzySubmission]


async def _team_names(session: AsyncSession, team_ids: set[int]) -> dict[int, str]:
    rows = await session.execute(
        select(FrenzyTeam.id, FrenzyTeam.name).where(FrenzyTeam.id.in_(team_ids))
    )
    return dict(rows.tuples().all())


def _bold_claim(sub: FrenzySubmission) -> str:
    name, rest = claim_parts(sub.submission_type, sub.payload or {})
    return f"**{plain(name)}**{plain(rest)}"


async def _post_feed(
    session: AsyncSession,
    valkey: Valkey,
    event_id: int,
    entries: Sequence[FeedEntry],
) -> None:
    names = await _team_names(session, {s.team_id for _, s in entries})
    lines: list[str] = []
    by_team: dict[int, list[str]] = {}
    for word, s in entries:
        team = names.get(s.team_id, "no team")
        line = feed_line(word, s.player_rsn, team, _bold_claim(s))
        lines.append(line)
        by_team.setdefault(s.team_id, []).append(line)
    await publish_team_feeds(session, valkey, event_id, by_team)
    event = await session.get(FrenzyEvent, event_id)
    if event is not None:
        await post_feed(event.feed_webhook_url, lines)


async def _item_points(
    session: AsyncSession, sub: FrenzySubmission, team: FrenzyTeam | None
) -> int | None:
    if team is None or sub.status != "approved" or sub.submission_type != "item":
        return None
    event = await session.get(FrenzyEvent, sub.event_id)
    if event is None:
        return None
    template = await session.get(FrenzyTemplate, event.template_id)
    return item_gain(template, team, sub.payload or {}) if template else None


async def _tell_game(
    session: AsyncSession, sub: FrenzySubmission, review: bool
) -> None:
    team = await session.get(FrenzyTeam, sub.team_id)
    points = await _item_points(session, sub, team)
    line = game_message(sub, review, team.name if team else "no team", points)
    if sub.status == "approved":
        await send_game_line(line)
        return
    account_hash = await hash_for_rsn(
        session, sub.player_rsn
    ) or await proven_hash_for_rsn(sub.player_rsn)
    if account_hash is None:
        logger.info("No ClanSocket account hash for {}, no game line", sub.player_rsn)
        return
    await send_game_line(line, account_hash)


def _arrival_word(sub: FrenzySubmission) -> str:
    return "Approved" if sub.status == "approved" else "Sent"


async def announce_new(
    session: AsyncSession,
    valkey: Valkey,
    subs: Sequence[FrenzySubmission],
    in_game: bool,
) -> None:
    """Feed lines and a standings redraw per event. `in_game` adds the game chat line.

    The clan lines for finished multipliers, Frenzy cards and climbs come last.
    """
    event_ids = sorted({s.event_id for s in subs})
    for event_id in event_ids:
        group = [(_arrival_word(s), s) for s in subs if s.event_id == event_id]
        await _post_feed(session, valkey, event_id, group)
        await publish_standings(session, valkey, event_id)
    if in_game:
        for sub in subs:
            await _tell_game(session, sub, review=False)
    for event_id in event_ids:
        await broadcast_progress(session, event_id)


async def announce_review(
    session: AsyncSession, valkey: Valkey, sub: FrenzySubmission, decided: bool
) -> None:
    """The standings redraw and the clan progress lines.

    A new decision also sends the game line and a feed line.
    """
    if decided and sub.status in ("approved", "rejected"):
        await _tell_game(session, sub, review=True)
        await _post_feed(
            session, valkey, sub.event_id, [(sub.status.capitalize(), sub)]
        )
    await publish_standings(session, valkey, sub.event_id)
    await broadcast_progress(session, sub.event_id)

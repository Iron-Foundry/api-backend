from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import PlayerRanking, PlayerSnapshot, UserAccount

_SNAPSHOT_VALUES = ("skills", "bosses", "activities", "ehp", "ehb", "fetched_at")
_RANKING_VALUES = (
    "rank",
    "points",
    "boss_points",
    "skill_points",
    "discord_user_id",
    "updated_at",
)


async def _upsert(
    session: AsyncSession,
    table: type[PlayerRanking] | type[PlayerSnapshot],
    rows: list[dict[str, Any]],
    values: tuple[str, ...],
) -> None:
    if not rows:
        return
    stmt = pg_insert(table).values(rows)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[text("lower(rsn)")],
            set_={name: stmt.excluded[name] for name in values},
        )
    )


async def store_ranking_run(
    session: AsyncSession,
    snapshot_rows: list[dict[str, Any]],
    ranked: list[dict[str, Any]],
    now: datetime,
) -> None:
    """Write one run's snapshots and rankings. Does not commit.

    WOM names are lower case, so a row the player already has keeps its spelling.
    """
    accounts = await session.execute(
        select(UserAccount.discord_user_id, UserAccount.rsn)
    )
    user_of = {row.rsn.lower(): row.discord_user_id for row in accounts}
    rankings = [
        {
            **{
                key: r[key]
                for key in ("rsn", "rank", "points", "boss_points", "skill_points")
            },
            "discord_user_id": user_of.get(r["rsn"].lower()),
            "updated_at": now,
        }
        for r in ranked
    ]
    await _upsert(session, PlayerSnapshot, snapshot_rows, _SNAPSHOT_VALUES)
    await _upsert(session, PlayerRanking, rankings, _RANKING_VALUES)

from __future__ import annotations

from sqlalchemy import delete, func, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Leaderboard, MemberGoals, PlayerRanking, PlayerSnapshot


async def move_unique_rows(session: AsyncSession, old_rsn: str, new_rsn: str) -> None:
    """Rename the rows of the tables with a unique key on the RSN. Does not commit.

    A row the new RSN already holds wins over the old RSN's row.
    """
    # Leaderboard has a composite PK; delete conflicting old rows before renaming.
    await session.execute(
        text(
            "DELETE FROM leaderboards"
            " WHERE lower(player_name) = lower(:old_rsn)"
            " AND EXISTS ("
            "   SELECT 1 FROM leaderboards l2"
            "   WHERE l2.player_name = :new_rsn"
            "   AND l2.activity = leaderboards.activity"
            "   AND l2.variant = leaderboards.variant"
            " )"
        ),
        {"old_rsn": old_rsn, "new_rsn": new_rsn},
    )
    await session.execute(
        update(Leaderboard)
        .where(func.lower(Leaderboard.player_name) == old_rsn.lower())
        .values(player_name=new_rsn)
    )

    # The ranking tables hold one row per lower-case RSN.
    # A row of the new RSN keeps its values and takes the new spelling.
    await session.execute(
        text(
            "INSERT INTO player_rankings (rsn, rank, points, boss_points, skill_points, discord_user_id, updated_at)"
            " SELECT :new_rsn, rank, points, boss_points, skill_points, discord_user_id, updated_at"
            " FROM player_rankings WHERE lower(rsn) = lower(:old_rsn)"
            " ON CONFLICT (lower(rsn)) DO UPDATE SET rsn = excluded.rsn"
        ),
        {"old_rsn": old_rsn, "new_rsn": new_rsn},
    )
    await session.execute(
        delete(PlayerRanking).where(func.lower(PlayerRanking.rsn) == old_rsn.lower())
    )

    await session.execute(
        text(
            "INSERT INTO player_snapshots (rsn, skills, bosses, activities, fetched_at)"
            " SELECT :new_rsn, skills, bosses, activities, fetched_at"
            " FROM player_snapshots WHERE lower(rsn) = lower(:old_rsn)"
            " ON CONFLICT (lower(rsn)) DO UPDATE SET rsn = excluded.rsn"
        ),
        {"old_rsn": old_rsn, "new_rsn": new_rsn},
    )
    await session.execute(
        delete(PlayerSnapshot).where(func.lower(PlayerSnapshot.rsn) == old_rsn.lower())
    )

    await session.execute(
        text(
            "INSERT INTO member_goals (discord_user_id, rsn, goals, share_token, carried_year, updated_at)"
            " SELECT discord_user_id, :new_rsn, goals, share_token, carried_year, updated_at"
            " FROM member_goals WHERE lower(rsn) = lower(:old_rsn)"
            " ON CONFLICT (discord_user_id, rsn) DO NOTHING"
        ),
        {"old_rsn": old_rsn, "new_rsn": new_rsn},
    )
    await session.execute(
        delete(MemberGoals).where(func.lower(MemberGoals.rsn) == old_rsn.lower())
    )

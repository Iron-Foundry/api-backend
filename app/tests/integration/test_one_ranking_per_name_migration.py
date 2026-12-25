"""Migration 0090 keeps the newest row of each name."""

from __future__ import annotations

import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import PlayerRanking, PlayerSnapshot

pytestmark = pytest.mark.integration

_MIGRATION = (
    Path(__file__).resolve().parents[3]
    / "alembic"
    / "versions"
    / "0090_one_ranking_per_name.py"
)
_NOW = datetime(2026, 12, 23, tzinfo=UTC)
_ROWS = [
    ("Sr6", _NOW - timedelta(days=9)),
    ("sr6", _NOW),
    ("LD Phorked", _NOW),
    ("ld phorked", _NOW - timedelta(days=2)),
    ("alone", _NOW - timedelta(days=90)),
]


def _migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0090", _MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def test_newest_row_of_a_name_stays(
    seed_engine: AsyncEngine, _truncate: None
) -> None:
    migration = _migration()
    async with AsyncSession(seed_engine) as session:
        # The rollback at the end brings both dropped indexes back.
        for table in migration.TABLES:
            await session.execute(text(f"DROP INDEX uq_{table}_rsn_lower"))
        for rsn, at in _ROWS:
            session.add(PlayerRanking(rsn=rsn, rank="Rank 1", points=1, updated_at=at))
            session.add(PlayerSnapshot(rsn=rsn, fetched_at=at))
        await session.flush()

        for table, written_at in migration.TABLES.items():
            await session.execute(migration.older_rows_statement(table, written_at))

        ranked = (await session.scalars(select(PlayerRanking.rsn))).all()
        kept = (await session.scalars(select(PlayerSnapshot.rsn))).all()
        await session.rollback()
    assert sorted(ranked) == sorted(kept) == ["LD Phorked", "alone", "sr6"]

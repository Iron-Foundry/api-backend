"""Migration 0093 drops the party tables, and its downgrade makes them again."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.ext.asyncio import AsyncEngine

pytestmark = pytest.mark.integration

_MIGRATION = (
    Path(__file__).resolve().parents[3]
    / "alembic"
    / "versions"
    / "0093_drop_parties.py"
)
_TABLES = {
    "parties",
    "party_chat_messages",
    "party_members",
    "party_notification_preferences",
}


def _migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0093", _MIGRATION)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _party_tables(connection: sa.Connection) -> set[str]:
    return _TABLES & set(sa.inspect(connection).get_table_names())


def _tables_after_each_step(connection: sa.Connection) -> list[set[str]]:
    migration = _migration()
    steps = [_party_tables(connection)]
    with Operations.context(MigrationContext.configure(connection)):
        for step in (migration.downgrade, migration.upgrade):
            step()
            steps.append(_party_tables(connection))
    return steps


async def test_downgrade_makes_the_tables_again(seed_engine: AsyncEngine) -> None:
    async with seed_engine.connect() as connection:
        steps = await connection.run_sync(_tables_after_each_step)
        await connection.rollback()
    assert steps == [set(), _TABLES, set()]

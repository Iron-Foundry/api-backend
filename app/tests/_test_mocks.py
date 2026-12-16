"""The mocked session and Valkey client the endpoint test fixtures hand to each route."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock


def session_mock() -> MagicMock:
    session = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    result.scalar.return_value = 0
    result.scalar_one.return_value = 0
    result.one_or_none.return_value = None
    result.one.return_value = (0, 0)
    result.scalars.return_value.all.return_value = []
    result.scalars.return_value.first.return_value = None
    result.fetchall.return_value = []
    result.rowcount = 0
    session.execute.return_value = result
    session.scalar_one_or_none.return_value = None
    session.scalar.return_value = 0
    session.get.return_value = None
    session.add = MagicMock()
    session.add_all = MagicMock()
    session.delete = MagicMock()
    session.expunge = MagicMock()
    session.expunge_all = MagicMock()
    return session


def valkey_mock() -> AsyncMock:
    valkey = AsyncMock()
    valkey.get.return_value = None
    valkey.set.return_value = True
    valkey.hgetall.return_value = {}
    return valkey

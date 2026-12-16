"""Shared fixtures for api-backend endpoint tests."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator, Callable
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx2 import ASGITransport, AsyncClient

from app.dependencies import (
    get_current_user,
    get_optional_user,
    get_session,
    get_valkey,
    verify_metrics_key,
)
from app.services.osrsclans.name_index import forget_indexes
from app.tests._staff_patches import staff_permission_patches
from app.tests._test_app import build_test_app
from app.tests._test_mocks import session_mock, valkey_mock
from app.tests._wom import mock_wom_instance as mock_wom_instance

os.environ.setdefault("PUBLIC_API_URL", "https://api.test")
os.environ.setdefault("JWT_SECRET", "api-test-secret-api-test-secret-01")
os.environ.setdefault(
    "CLANSOCKET_DESTINATION_SECRET", "oscw_api-test-clansocket-secret"
)
os.environ.setdefault("OSRSCLANS_CLAN_TOKEN", "api-test-clan-token")
os.environ.setdefault("OSRSCLANS_CLAN_SLUG", "test-clan")

TEST_USER: dict[str, Any] = {
    "sub": "111222333444555666",
    "username": "TestUser",
    "avatar": None,
    "exp": 9999999999,
}

_app = build_test_app()


@pytest.fixture
def mock_session() -> MagicMock:
    return session_mock()


@pytest.fixture(autouse=True)
def _fresh_name_indexes() -> None:
    """Each test builds the OSRS name indexes from its own stubbed answers."""
    forget_indexes()


@pytest.fixture
def mock_valkey() -> AsyncMock:
    return valkey_mock()


def _base_overrides(
    session: MagicMock, valkey: AsyncMock
) -> dict[Any, Callable[..., Any]]:
    async def _sess() -> AsyncGenerator[MagicMock]:
        yield session

    return {
        get_session: _sess,
        get_valkey: lambda: valkey,
        verify_metrics_key: lambda: None,
    }


@pytest.fixture
async def anon_client(
    mock_session: MagicMock, mock_valkey: AsyncMock
) -> AsyncGenerator[AsyncClient]:
    _app.dependency_overrides = _base_overrides(mock_session, mock_valkey)
    async with AsyncClient(
        transport=ASGITransport(app=_app),
        base_url="http://test",
        headers={"Authorization": "Bearer invalid.token.here"},
        follow_redirects=True,
    ) as ac:
        yield ac
    _app.dependency_overrides.clear()


def _user_overrides(
    session: MagicMock, valkey: AsyncMock
) -> dict[Any, Callable[..., Any]]:
    overrides = _base_overrides(session, valkey)
    overrides[get_current_user] = lambda: TEST_USER
    overrides[get_optional_user] = lambda: TEST_USER
    return overrides


@pytest.fixture
async def auth_client(
    mock_session: MagicMock, mock_valkey: AsyncMock
) -> AsyncGenerator[AsyncClient]:
    _app.dependency_overrides = _user_overrides(mock_session, mock_valkey)
    async with AsyncClient(
        transport=ASGITransport(app=_app),
        base_url="http://test",
        follow_redirects=True,
    ) as ac:
        yield ac
    _app.dependency_overrides.clear()


@pytest.fixture
async def no_redirect_auth_client(
    mock_session: MagicMock, mock_valkey: AsyncMock
) -> AsyncGenerator[AsyncClient]:
    _app.dependency_overrides = _user_overrides(mock_session, mock_valkey)
    async with AsyncClient(
        transport=ASGITransport(app=_app),
        base_url="http://test",
        follow_redirects=False,
    ) as ac:
        yield ac
    _app.dependency_overrides.clear()


@pytest.fixture
async def staff_client(
    mock_session: MagicMock, mock_valkey: AsyncMock
) -> AsyncGenerator[AsyncClient]:
    _app.dependency_overrides = _user_overrides(mock_session, mock_valkey)
    with staff_permission_patches():
        async with AsyncClient(
            transport=ASGITransport(app=_app),
            base_url="http://test",
            follow_redirects=True,
        ) as ac:
            yield ac
    _app.dependency_overrides.clear()

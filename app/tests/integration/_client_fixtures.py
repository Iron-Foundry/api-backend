"""The real app, booted once per worker, and the clients the integration tests drive."""

from __future__ import annotations

from collections.abc import AsyncGenerator

import pytest
from fastapi import FastAPI
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.tests.conftest import TEST_USER
from app.tests.integration import _truncation as truncation

_lifespan = pytest.importorskip("asgi_lifespan")


@pytest.fixture(scope="session")
async def app(_env: dict[str, str]) -> AsyncGenerator[FastAPI]:
    """Booting the lifespan per test cost ~1.45s each - it opens Postgres and
    Valkey, warms the osrs caches and starts every background service. The
    per-test isolation that matters is the database, which `_truncate` gives.
    """
    from app.main import app as real_app

    async with _lifespan.LifespanManager(real_app):
        yield real_app


@pytest.fixture
async def _truncate(
    app: FastAPI, engine: AsyncEngine, _truncate_statement: str | None
) -> None:
    """Reset the shared app and empty every table.

    Every client fixture depends on this, so it is the one place that runs
    before all of them - which is what makes the override reset safe when a
    test pulls in two clients at once. The truncation retries past the app's own
    background writers; see ``_truncation``.
    """
    app.dependency_overrides.clear()
    if _truncate_statement is None:
        return
    await truncation.truncate_all(engine, _truncate_statement)


def _asgi(app: FastAPI, *, authed: bool) -> AsyncClient:
    """A client onto the shared app. `_truncate` has already reset it."""
    from app.dependencies import get_current_user, get_optional_user

    if authed:
        app.dependency_overrides[get_current_user] = lambda: TEST_USER
        app.dependency_overrides[get_optional_user] = lambda: TEST_USER
    return AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
        follow_redirects=True,
    )


@pytest.fixture
async def client(app: FastAPI, _truncate: None) -> AsyncGenerator[AsyncClient]:
    async with _asgi(app, authed=True) as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
async def anon_client(app: FastAPI, _truncate: None) -> AsyncGenerator[AsyncClient]:
    """Unauthenticated client, for asserting what a public surface hands out."""
    async with _asgi(app, authed=False) as ac:
        yield ac


@pytest.fixture
async def staff_client(app: FastAPI, _truncate: None) -> AsyncGenerator[AsyncClient]:
    """Authed client whose permission checks all pass (staff-gated endpoints)."""
    from app.tests._staff_patches import staff_permission_patches

    with staff_permission_patches():
        async with _asgi(app, authed=True) as ac:
            yield ac
    app.dependency_overrides.clear()

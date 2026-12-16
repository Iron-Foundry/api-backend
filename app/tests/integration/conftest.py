"""Real-infra fixtures: boot Postgres + Valkey and run the real app on them.

Unlike the mocked suite in the parent conftest, these fixtures run the actual
`app.main:app` through its lifespan against live Postgres and Valkey, with
Alembic migrations applied. Selected only under `-m integration`.

The endpoints come from the test runner (`TEST_DATABASE_URL` / `TEST_VALKEY_URI`,
one container pair shared by every module) when it supplies them, and from
throwaway testcontainers otherwise, so a hand-run `uv run pytest -m integration`
still works. Each pytest-xdist worker then gets its own cloned database and its
own Valkey logical database - see `_infra`.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncGenerator, Iterator

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.tests.integration import _infra as infra
from app.tests.integration import _truncation as truncation
from app.tests.integration._client_fixtures import (  # noqa: F401
    _truncate,
    anon_client,
    app,
    client,
    staff_client,
)
from app.tests.integration._live_host_stubs import (  # noqa: F401
    _no_live_osrsclans,
    _no_live_wom_sources,
)

pytestmark = pytest.mark.integration

_docker = pytest.importorskip("docker")
_tc_postgres = pytest.importorskip("testcontainers.postgres")
_tc_container = pytest.importorskip("testcontainers.core.container")


def _docker_available() -> bool:
    try:
        _docker.from_env().ping()
        return True
    except Exception:
        return False


@pytest.fixture(scope="session")
def _endpoints() -> Iterator[dict[str, str]]:
    runner_db = os.getenv("TEST_DATABASE_URL")
    runner_valkey = os.getenv("TEST_VALKEY_URI")
    if runner_db and runner_valkey:
        yield {"database_url": infra.async_url(runner_db), "valkey_uri": runner_valkey}
        return

    if not _docker_available():
        pytest.skip("Docker is not available for integration tests")

    postgres = _tc_postgres.PostgresContainer("postgres:17-alpine", driver="asyncpg")
    valkey = _tc_container.DockerContainer("valkey/valkey:8-alpine").with_exposed_ports(
        6379
    )
    postgres.start()
    valkey.start()
    try:
        host = valkey.get_container_host_ip()
        port = valkey.get_exposed_port(6379)
        infra.wait_port(host, port)
        yield {
            "database_url": postgres.get_connection_url(),
            "valkey_uri": f"redis://{host}:{port}",
        }
    finally:
        valkey.stop()
        postgres.stop()


@pytest.fixture(scope="session")
def _env(_endpoints: dict[str, str], worker_id: str) -> dict[str, str]:
    """Clone the migrated template into this worker's own database."""
    base_url = _endpoints["database_url"]
    target = infra.worker_database(worker_id)

    def _migrate() -> None:
        from alembic.config import Config

        from alembic import command

        os.environ["DATABASE_URL"] = infra.with_database(base_url, infra.TEMPLATE_DB)
        command.upgrade(Config("alembic.ini"), "head")

    asyncio.run(infra.provision_database(base_url, target, _migrate))

    database_url = infra.with_database(base_url, target)
    valkey_uri = infra.worker_valkey_uri(_endpoints["valkey_uri"], worker_id)
    os.environ["DATABASE_URL"] = database_url
    os.environ["VALKEY_URI"] = valkey_uri
    return {"database_url": database_url, "valkey_uri": valkey_uri}


@pytest.fixture
def db_url(_env: dict[str, str]) -> str:
    return _env["database_url"]


@pytest.fixture(scope="session")
async def engine(_env: dict[str, str]) -> AsyncGenerator[AsyncEngine]:
    """One engine for the whole worker - seeding, asserting and truncation."""
    created = create_async_engine(_env["database_url"])
    try:
        yield created
    finally:
        await created.dispose()


@pytest.fixture(scope="session")
async def _truncate_statement(engine: AsyncEngine) -> str | None:
    async with engine.connect() as conn:
        result = await conn.execute(
            sa.text(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'public' "
                "AND tablename != 'alembic_version'"
            )
        )
        return truncation.build_truncate_statement(list(result.scalars().all()))


@pytest.fixture
async def seed_engine(engine: AsyncEngine) -> AsyncEngine:
    """A engine bound to this worker, for seeding and asserting."""
    return engine

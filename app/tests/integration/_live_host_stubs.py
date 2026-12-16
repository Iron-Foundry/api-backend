"""The integration suite never reaches a live external host: each unstubbed call answers 404."""

from __future__ import annotations

from collections.abc import Iterator

import httpx2
import pytest

from app.services.osrsclans import client as osrsclans_client
from app.services.wom_metric_names import sources as wom_sources


@pytest.fixture(scope="session", autouse=True)
def _no_live_osrsclans() -> Iterator[None]:
    """The real lifespan starts the name index service, which calls OSRSClans.

    A 404 starts no cooldown, so it leaves the shared Valkey clean for the cache
    tests.
    """
    previous = osrsclans_client._transport
    osrsclans_client._transport = httpx2.MockTransport(
        lambda _: httpx2.Response(404, json={})
    )
    yield
    osrsclans_client._transport = previous


@pytest.fixture(scope="session", autouse=True)
def _no_live_wom_sources() -> Iterator[None]:
    """The startup fill of wom_metric_names never reaches GitHub."""
    previous = wom_sources._transport
    wom_sources._transport = httpx2.MockTransport(lambda _: httpx2.Response(404))
    yield
    wom_sources._transport = previous

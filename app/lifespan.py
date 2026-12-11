"""The app lifespan: check settings, open Postgres and Valkey, start and stop services."""

from __future__ import annotations

import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from loguru import logger
from valkey.asyncio import Valkey

from app.db import create_engine, create_session_factory
from app.dependencies import jwt_secret
from app.routers import frenzy
from app.routers.config import _ALL_SERVICE_KEYS, get_service_toggles
from app.routers.frenzy._clansocket_batch import clansocket_secret
from app.service_registry import build_service_registry
from app.services.bulk_gains import BulkGainsService
from app.services.ccingest_metrics import collector as ccingest_collector
from app.services.connection_manager import connection_manager
from app.services.endpoint_metrics import EndpointMetricsService
from app.services.http.wom_queue import init_wom_queue
from app.services.osrsclans.clan_broadcast import clan_slug, clan_token
from app.services.osrsclans.images import public_api_url
from app.services.osrsclans.name_index_service import NameIndexService
from app.services.outbound_metrics import _collector as _outbound_collector
from app.services.outbound_metrics.service import OutboundMetricsService
from app.services.toggle_dispatch import ToggleDispatchService
from app.services.websocket_metrics import WebSocketMetricsService
from app.services.wom_metrics import WomMetricsService
from app.services.ws_registry import WsRegistry

DATABASE_URL = os.getenv("DATABASE_URL", "")
VALKEY_URI = os.getenv("VALKEY_URI", "redis://localhost:6379")


def check_settings() -> None:
    """Fail at startup when a required setting is missing."""
    logger.info("Public API address for image links: {}", public_api_url())
    jwt_secret()
    clansocket_secret()
    clan_token()
    logger.info("OSRSClans clan for game chat lines: {}", clan_slug())


async def _service_toggles(app: FastAPI) -> dict[str, bool]:
    if not app.state.session_factory:
        return dict.fromkeys(_ALL_SERVICE_KEYS, True)
    try:
        async with app.state.session_factory() as session:
            return await get_service_toggles(session)
    except Exception as exc:
        logger.warning(
            "Could not read service toggles ({}), defaulting all enabled", exc
        )
        return dict.fromkeys(_ALL_SERVICE_KEYS, True)


def _open_postgres(app: FastAPI) -> None:
    if DATABASE_URL:
        logger.info("Connecting to PostgreSQL...")
        engine = create_engine(DATABASE_URL)
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
    else:
        logger.warning("DATABASE_URL not set - PostgreSQL disabled")
        app.state.engine = None
        app.state.session_factory = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    check_settings()
    _open_postgres(app)
    wom_queue = init_wom_queue()
    await wom_queue.start()

    logger.info("Connecting to Valkey at {}...", VALKEY_URI)
    app.state.valkey = Valkey.from_url(VALKEY_URI)
    await frenzy.warm_osrs_caches(app.state.valkey)
    name_index_service = NameIndexService(app.state.valkey)
    await name_index_service.start()
    toggles = await _service_toggles(app)

    # The connection census is correctness plumbing rather than a feature, so it
    # is not in the toggle registry - nothing should be able to switch it off.
    app.state.ws_registry = WsRegistry(app.state.valkey, connection_manager)
    await app.state.ws_registry.start()

    registry = build_service_registry(
        VALKEY_URI, app.state.valkey, app.state.session_factory
    )
    app.state.service_registry = registry
    app.state.ranking_service = registry["ranking"]
    app.state.bulk_gains_service = (
        BulkGainsService(app.state.session_factory)
        if app.state.session_factory
        else None
    )
    for key, svc in registry.items():
        if svc is not None and toggles.get(key, True):
            await svc.start()
        elif svc is not None:
            logger.info("Service {} disabled by config - skipping start", key)

    # Carries staff toggles to every worker's registry, so it must not be in the
    # registry it applies to - nothing should be able to switch off the switch.
    app.state.toggle_dispatch = ToggleDispatchService(VALKEY_URI, registry)
    await app.state.toggle_dispatch.start()

    metrics_services = [
        EndpointMetricsService(
            app.state.endpoint_metrics_collector, app.state.session_factory
        ),
        WebSocketMetricsService(
            connection_manager,
            app.state.session_factory,
            ccingest_collector,
            registry=app.state.ws_registry,
        ),
        WomMetricsService(app.state.session_factory),
        OutboundMetricsService(_outbound_collector, app.state.session_factory),
    ]
    for service in metrics_services:
        await service.start()
    yield
    for service in reversed(metrics_services):
        await service.stop()
    await app.state.toggle_dispatch.stop()
    for svc in registry.values():
        if svc is not None and svc.is_running:
            await svc.stop()
    await app.state.ws_registry.stop()
    await name_index_service.stop()
    await wom_queue.stop()
    if app.state.engine:
        logger.info("Closing PostgreSQL connection...")
        await app.state.engine.dispose()
    logger.info("Closing Valkey connection...")
    await app.state.valkey.aclose()

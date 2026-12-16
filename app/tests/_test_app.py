"""The FastAPI app the endpoint tests drive: every router, with the lifespan services mocked."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from app.docs import (
    DESCRIPTION,
    SERVERS,
    TAGS_METADATA,
    install_openapi_customization,
    render_reference,
)
from app.routers import (
    assets,
    auth,
    badges,
    ccdispatch,
    clan,
    clansocket,
    config,
    content,
    events,
    feedback,
    frenzy,
    members,
    meta,
    metrics,
    music,
    parties,
    ranking,
    reference,
    role_panels,
    runelite_configs,
    staff,
    surveys,
    ticket_config,
    tilerace,
)
from app.routers import (
    discord as discord_router,
)
from app.services.osrsclans.cooldown import install_cooldown_handler
from app.version import VERSION

ROUTERS = [
    auth.router,
    assets.router,
    badges.router,
    ccdispatch.router,
    clan.router,
    clansocket.router,
    config.router,
    content.router,
    discord_router.router,
    events.router,
    feedback.router,
    frenzy.router,
    members.router,
    meta.router,
    metrics.router,
    music.router,
    parties.router,
    ranking.router,
    reference.router,
    role_panels.router,
    runelite_configs.router,
    staff.router,
    surveys.router,
    ticket_config.router,
    tilerace.router,
]


def _ranking_service() -> MagicMock:
    service = MagicMock()
    service.last_run_at = None
    service.player_count = 0
    service.last_error = None
    service.service_active = True
    service.is_running = False
    service.run = AsyncMock()
    service.preview = AsyncMock(return_value=[])
    return service


def _bulk_gains_service() -> MagicMock:
    service = MagicMock()
    service.fetch_and_store = AsyncMock(return_value=0)
    service.list_batches = AsyncMock(return_value=[])
    service.get_batch_players = AsyncMock(return_value=[])
    service.get_player_gains = AsyncMock(return_value=None)
    service.find_batch_for_range = AsyncMock(return_value=None)
    return service


def _ws_registry() -> AsyncMock:
    registry = AsyncMock()
    registry.is_connected = AsyncMock(return_value=True)
    registry.count = AsyncMock(return_value=0)
    registry.totals = AsyncMock(return_value=(0, 0))
    return registry


def build_test_app() -> FastAPI:
    app = FastAPI(
        title="The Foundry API",
        version=VERSION,
        description=DESCRIPTION,
        openapi_tags=TAGS_METADATA,
        servers=SERVERS,
        docs_url=None,
        redoc_url=None,
    )
    install_openapi_customization(app)
    install_cooldown_handler(app)
    for router in ROUTERS:
        app.include_router(router)
    app.state.ranking_service = _ranking_service()
    app.state.bulk_gains_service = _bulk_gains_service()
    app.state.session_factory = MagicMock()
    app.state.valkey = AsyncMock()
    app.state.ws_registry = _ws_registry()

    @app.get("/docs", include_in_schema=False)
    async def _scalar_docs() -> HTMLResponse:
        return render_reference(app.openapi_url or "/openapi.json", app.title)

    return app

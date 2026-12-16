import os
import time

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from starlette.middleware.base import RequestResponseEndpoint
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.docs import (
    DESCRIPTION,
    SERVERS,
    TAGS_METADATA,
    install_openapi_customization,
    render_reference,
)
from app.lifespan import lifespan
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
from app.services.endpoint_metrics import EndpointMetricsCollector
from app.services.osrsclans.cooldown import install_cooldown_handler
from app.version import VERSION

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
_ALLOWED_ORIGINS = [o.strip() for o in FRONTEND_URL.split(",") if o.strip()]


app = FastAPI(
    title="The Foundry API",
    version=VERSION,
    description=DESCRIPTION,
    openapi_tags=TAGS_METADATA,
    servers=SERVERS,
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
)
install_openapi_customization(app)
install_cooldown_handler(app)
app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")

_collector = EndpointMetricsCollector()
app.state.endpoint_metrics_collector = _collector

app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def _request_metrics_middleware(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    req_bytes = int(request.headers.get("content-length", 0))
    start = time.monotonic()
    response = await call_next(request)
    duration_ms = (time.monotonic() - start) * 1000
    resp_bytes = int(response.headers.get("content-length", 0))
    route = request.scope.get("route")
    path = route.path if route else request.url.path
    _collector.record(
        request.method, path, response.status_code, duration_ms, req_bytes, resp_bytes
    )
    return response


app.include_router(meta.router)
app.include_router(assets.router)
app.include_router(auth.router)
app.include_router(clan.router)
app.include_router(metrics.router)
app.include_router(config.router)
app.include_router(discord_router.router)
app.include_router(events.router)
app.include_router(ccdispatch.router)
app.include_router(clansocket.router)
app.include_router(members.router)
app.include_router(music.router)
app.include_router(parties.router)
app.include_router(ranking.router)
app.include_router(reference.router)
app.include_router(role_panels.router)
app.include_router(runelite_configs.router)
app.include_router(staff.router)
app.include_router(surveys.router)
app.include_router(feedback.router)
app.include_router(badges.router)
app.include_router(content.router)
app.include_router(frenzy.router)
app.include_router(tilerace.router)
app.include_router(ticket_config.router)


@app.get("/docs", include_in_schema=False)
async def scalar_docs() -> HTMLResponse:
    return render_reference(app.openapi_url or "/openapi.json", app.title)

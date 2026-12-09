"""Send one OSRSClans query through the OSRSClans client, and cache each answer in Valkey.

OSRSClans sends `Cache-Control: public, max-age=3600` on its data and image
routes, so a cached answer stays current for an hour. One query is one request;
a caller must not fetch per row. Identical queries in flight in one worker share
one request, and a failure pauses all calls (`cooldown`).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import httpx2
from osrsclans import ApiError, AsyncClient, UnexpectedStatus
from pydantic import BaseModel
from valkey.asyncio import Valkey

from app.services.osrsclans.ask import OsrsClansAsk, cache_key, wire_answer
from app.services.osrsclans.cooldown import (
    DEFAULT_COOLDOWN_SECONDS,
    cooldown_for,
    raise_if_cooling_down,
    start_cooldown,
)

OSRSCLANS_URL = "https://osrsclans.cc"
CACHE_TTL_SECONDS = 3600
_HEADERS = {"User-Agent": "The Foundry Project - clan event tracker"}
_TIMEOUT = httpx2.Timeout(10.0)

_transport: httpx2.AsyncBaseTransport | None = None
_in_flight: dict[str, asyncio.Task[Any]] = {}

type OsrsClansCall[R] = Callable[[AsyncClient], Awaitable[R]]


class OsrsClansError(Exception):
    """OSRSClans did not answer the query. `cooldown` is the pause it calls for."""

    def __init__(self, message: str, cooldown: int | None = None) -> None:
        super().__init__(message)
        self.cooldown = cooldown


class OsrsClansNotFoundError(OsrsClansError):
    """OSRSClans answered 404: the thing asked for does not exist."""


def _refusal(exc: ApiError, response: httpx2.Response) -> OsrsClansError:
    if exc.status_code == 404:
        return OsrsClansNotFoundError(f"OSRSClans answered 404 for {response.url.path}")
    return OsrsClansError(
        f"OSRSClans answered {exc.status_code}", cooldown_for(response)
    )


async def _send[R](call: OsrsClansCall[R]) -> tuple[R, httpx2.Response]:
    answers: list[httpx2.Response] = []

    # The client's errors carry no headers, and the pause reads `Retry-After`.
    async def keep(response: httpx2.Response) -> None:
        answers.append(response)

    pool = {"transport": _transport, "event_hooks": {"response": [keep]}}
    async with AsyncClient(
        base_url=OSRSCLANS_URL, timeout=_TIMEOUT, headers=_HEADERS, httpx_args=pool
    ) as api:
        try:
            return await call(api), answers[-1]
        except httpx2.RequestError as exc:
            raise OsrsClansError(
                "OSRSClans is not reachable", DEFAULT_COOLDOWN_SECONDS
            ) from exc
        except ApiError as exc:
            raise _refusal(exc, answers[-1]) from exc
        except UnexpectedStatus as exc:
            raise OsrsClansError(f"OSRSClans answered {exc.status_code}") from exc


async def _send_or_cool[R](
    valkey: Valkey, call: OsrsClansCall[R]
) -> tuple[R, httpx2.Response]:
    try:
        return await _send(call)
    except OsrsClansError as exc:
        if exc.cooldown:
            await start_cooldown(valkey, exc.cooldown)
        raise


def _forget(key: str, task: asyncio.Task[Any]) -> None:
    if _in_flight.get(key) is task:
        del _in_flight[key]
    if not task.cancelled():
        task.exception()


async def guarded_call[R](
    valkey: Valkey, key: str, call: OsrsClansCall[R]
) -> tuple[R, httpx2.Response]:
    """Return one OSRSClans answer and its response, shared by all callers of `key`.

    Raises `OsrsClansCoolingDownError` without a request while a pause runs. A
    timeout, a 429 or a 5xx starts a pause. The sharing holds in one worker.
    """
    await raise_if_cooling_down(valkey)
    task = _in_flight.get(key)
    # A task belongs to one event loop; a second app on another loop sends its own.
    if task is None or task.get_loop() is not asyncio.get_running_loop():
        task = asyncio.create_task(_send_or_cool(valkey, call))
        _in_flight[key] = task
        task.add_done_callback(lambda done: _forget(key, done))
    return await asyncio.shield(task)


async def cached_page[M: BaseModel](
    valkey: Valkey, ask: OsrsClansAsk, model: type[M]
) -> M:
    """Return the answer of one query as `model`, from the cache when a copy is current."""
    key = cache_key(ask)
    cached = await valkey.get(key)
    if cached:
        return model.model_validate_json(cached)
    answer, _ = await guarded_call(valkey, key, ask.send)
    page = model.model_validate(wire_answer(answer))
    await valkey.set(key, page.model_dump_json(), ex=CACHE_TTL_SECONDS)
    return page

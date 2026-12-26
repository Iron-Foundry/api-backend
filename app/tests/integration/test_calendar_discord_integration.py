"""The calendar on real Postgres and Valkey, with a stand-in for the Discord bot."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from httpx2 import AsyncClient
from valkey.asyncio import Valkey

from app.routers.calendar._bot import claim_key, image_key, reply_key
from app.routers.calendar._events_cache import (
    drop_events,
    read_events,
    read_version,
    save_events,
)
from app.routers.calendar.schemas import CalendarEvents
from app.routers.clan._constants import _COMPS_FRESH_KEY
from app.tests.conftest import TEST_USER

FIXTURES = Path(__file__).resolve().parents[4] / "fixtures"
KEY = "calendar-key"
HEADERS = {"verification-code": KEY}
BANNER = {"file": ("banner.png", b"png", "image/png")}

pytestmark = [
    pytest.mark.integration,
    pytest.mark.xdist_group("valkey_pubsub"),
    pytest.mark.skipif(not FIXTURES.exists(), reason="root fixtures/ not present"),
]


def _fixture() -> dict[str, Any]:
    return json.loads((FIXTURES / "calendar_discord.json").read_text())


@pytest.fixture(autouse=True)
def _setup(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("app.dependencies._METRICS_API_KEY", KEY)
    monkeypatch.setattr("app.routers.assets._shared.UPLOAD_DIR", tmp_path)


@pytest.fixture
async def valkey(staff_client: AsyncClient) -> AsyncGenerator[Valkey]:
    """A client on the test's Valkey, with the one planned competition of the fixture."""
    client = Valkey.from_url(os.environ["VALKEY_URI"])
    event = _fixture()["site_events"]["events"][0]
    competition = {
        "id": event["event_id"],
        "title": event["name"],
        "metric": "hunter",
        "startsAt": event["starts_at"],
        "endsAt": event["ends_at"],
        "status": "upcoming",
    }
    await client.set(_COMPS_FRESH_KEY, json.dumps([competition]))
    await drop_events(client)
    yield client
    await client.delete(_COMPS_FRESH_KEY)
    await drop_events(client)
    await client.aclose()


@asynccontextmanager
async def _bot(valkey: Valkey, reply: dict[str, Any]) -> AsyncGenerator[list[Any]]:
    """Answers the first command with `reply`, and lists it with its image."""
    seen: list[Any] = []

    async def answer(pubsub: Any) -> None:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            command = json.loads(message["data"])
            seen.extend([command, await valkey.get(image_key(command["request_id"]))])
            key = reply_key(command["request_id"])
            await valkey.rpush(key, json.dumps(reply))  # type: ignore[misc]
            return

    async with valkey.pubsub() as pubsub:
        await pubsub.subscribe(_fixture()["channel"])
        await pubsub.get_message(timeout=5)
        task = asyncio.create_task(answer(pubsub))
        try:
            yield seen
        finally:
            task.cancel()


def _stored(folder: Path) -> list[str]:
    return [path.name for path in folder.iterdir()]


async def _events(client: AsyncClient) -> list[dict[str, Any]]:
    return (await client.get("/calendar/events")).json()["events"]


async def _report(client: AsyncClient, events: list[dict[str, Any]]) -> None:
    resp = await client.post(
        "/calendar/discord/events", json={"events": events}, headers=HEADERS
    )
    assert resp.status_code == 204, resp.text


async def test_reported_event_shows_then_cancels(
    staff_client: AsyncClient, valkey: Valkey
) -> None:
    report = _fixture()["report"]["events"]

    await _report(staff_client, report)
    shown = [event for event in await _events(staff_client) if event["host"]]
    await _report(staff_client, [])

    assert [(event["id"], event["host"]) for event in shown] == [
        (report[0]["id"], "Oakheart")
    ]
    assert [event["kind"] for event in await _events(staff_client)] == ["competition"]


async def test_started_event_stays_as_past(
    staff_client: AsyncClient, valkey: Valkey
) -> None:
    now = datetime.now(UTC)
    running = {
        **_fixture()["report"]["events"][0],
        "starts_at": (now - timedelta(hours=1)).isoformat(),
        "ends_at": None,
    }

    await _report(staff_client, [running])
    await _report(staff_client, [])

    (past,) = [e for e in await _events(staff_client) if e["kind"] == "discord"]
    assert datetime.fromisoformat(past["ends_at"]) <= datetime.now(UTC)


async def test_site_events_match_contract(
    staff_client: AsyncClient, valkey: Valkey
) -> None:
    resp = await staff_client.get("/calendar/discord/site-events", headers=HEADERS)

    expected = _fixture()["site_events"]["events"][0]
    (event,) = resp.json()["events"]
    assert set(event) == set(expected)
    assert event["location"].endswith("/competitions/170500")


@pytest.mark.parametrize(
    ("method", "path"),
    [("POST", "events"), ("GET", "site-events"), ("POST", "covers")],
)
async def test_bot_routes_refuse_a_wrong_key(
    staff_client: AsyncClient, method: str, path: str
) -> None:
    resp = await staff_client.request(
        method, f"/calendar/discord/{path}", headers={"verification-code": "wrong"}
    )

    assert resp.status_code in (401, 403)


async def test_cold_competitions_refuse_the_bot(
    staff_client: AsyncClient, valkey: Valkey
) -> None:
    await valkey.delete(_COMPS_FRESH_KEY)

    resp = await staff_client.get("/calendar/discord/site-events", headers=HEADERS)

    assert resp.status_code == 503


async def test_created_event_names_its_staff_host(
    staff_client: AsyncClient, valkey: Valkey
) -> None:
    fixture = _fixture()
    row = {**fixture["report"]["events"][0], "host_name": None}
    await _report(staff_client, [row])

    async with _bot(valkey, fixture["reply"]) as seen:
        resp = await staff_client.post(
            "/calendar/discord-events", json=fixture["commands"]["create"]["event"]
        )

    assert resp.json() == {"id": row["id"]}
    assert set(seen[0]) == set(fixture["commands"]["create"])
    assert seen[0]["event"] == fixture["commands"]["create"]["event"]
    hosts = [e["host"] for e in await _events(staff_client) if e["kind"] == "discord"]
    assert hosts == [TEST_USER["username"]]


async def test_late_list_of_a_worker_is_ignored(valkey: Valkey) -> None:
    before = await read_version(valkey)

    await drop_events(valkey)
    await save_events(valkey, before, CalendarEvents(events=[], has_competitions=True))

    assert await read_events(valkey, await read_version(valkey)) is None


@pytest.mark.parametrize(
    ("has_started", "answer"),
    [(False, "Nothing was changed"), (True, "Check the calendar")],
)
async def test_unanswered_command_cannot_start_later(
    staff_client: AsyncClient,
    valkey: Valkey,
    monkeypatch: pytest.MonkeyPatch,
    has_started: bool,
    answer: str,
) -> None:
    fixture = _fixture()
    monkeypatch.setattr("app.routers.calendar._bot._WAIT_SECONDS", 1)
    async with valkey.pubsub() as pubsub:
        await pubsub.subscribe(fixture["channel"])
        await pubsub.get_message(timeout=5)
        request = asyncio.create_task(
            staff_client.post(
                "/calendar/discord-events",
                json=fixture["commands"]["create"]["event"],
            )
        )
        message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=5)
        assert message is not None
        claim = claim_key(json.loads(message["data"])["request_id"])
        if has_started:
            await valkey.set(claim, "bot")
        resp = await request

    assert resp.status_code == 504
    assert answer in resp.json()["detail"]
    assert not await valkey.set(claim, "bot", nx=True)


async def test_discord_refusal_reaches_staff(
    staff_client: AsyncClient, valkey: Valkey
) -> None:
    fixture = _fixture()
    await _report(staff_client, fixture["report"]["events"])

    async with _bot(valkey, fixture["refusal"]):
        resp = await staff_client.delete(
            f"/calendar/discord-events/{fixture['reply']['event_id']}"
        )

    assert resp.status_code == 502
    assert "Missing Permissions" in resp.json()["detail"]


async def test_discord_banner_travels_to_the_bot(
    staff_client: AsyncClient, valkey: Valkey
) -> None:
    fixture = _fixture()
    await _report(staff_client, fixture["report"]["events"])

    async with _bot(valkey, fixture["reply"]) as seen:
        resp = await staff_client.put(
            f"/calendar/banners/discord/{fixture['reply']['event_id']}", files=BANNER
        )

    assert resp.status_code == 204, resp.text
    assert set(seen[0]) == set(fixture["commands"]["cover"])
    assert seen[1] is not None


async def test_site_banner_uploads_syncs_and_leaves(
    staff_client: AsyncClient, valkey: Valkey, tmp_path: Path
) -> None:
    url = "/calendar/banners/competition/170500"

    await staff_client.put(url, files=BANNER)
    await staff_client.put(url, files=BANNER)
    (event,) = await _events(staff_client)
    cover = {**_fixture()["cover"], "banner_path": event["banner_url"]}
    await staff_client.post("/calendar/discord/covers", json=cover, headers=HEADERS)
    wanted = await staff_client.get("/calendar/discord/site-events", headers=HEADERS)
    files = _stored(tmp_path)
    removed = await staff_client.delete(url)

    assert [f"/assets/file/{name}" for name in files] == [event["banner_url"]]
    assert wanted.json()["events"][0]["cover_url"] == cover["image_url"]
    assert removed.status_code == 204
    assert _stored(tmp_path) == []
    assert (await _events(staff_client))[0]["banner_url"] is None


async def test_banner_of_a_wrong_type_is_refused(
    staff_client: AsyncClient, valkey: Valkey
) -> None:
    file = {"file": ("banner.svg", b"<svg/>", "image/svg+xml")}

    resp = await staff_client.put("/calendar/banners/competition/1", files=file)

    assert resp.status_code == 400

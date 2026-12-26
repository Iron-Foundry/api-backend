"""The calendar's merge of site and Discord events, and the event staff send."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock

import pytest
from httpx2 import AsyncClient
from pydantic import ValidationError

from app.db.models import DiscordEvent
from app.routers.calendar._bot import SITE_URL
from app.routers.calendar.events import merge_events
from app.routers.calendar.schemas import CalendarEvent, DiscordEventBody

START = datetime(2030, 1, 5, 19, tzinfo=UTC)
BODY: dict[str, Any] = {
    "name": "Nex mass",
    "starts_at": START,
    "ends_at": START + timedelta(hours=2),
    "location": "Ancient Prison",
}


def _site_event() -> CalendarEvent:
    return CalendarEvent(
        kind="competition",
        id="7",
        title="Sotw - Hunter",
        starts_at=START + timedelta(days=1),
        ends_at=START + timedelta(days=8),
        path="/competitions/7",
    )


def _discord_event(event_id: int, location: str) -> DiscordEvent:
    return DiscordEvent(
        id=event_id,
        name=f"Discord {event_id}",
        description="",
        starts_at=START,
        ends_at=None,
        location=location,
        host_name="Oakheart",
        interested=3,
        interested_names=["Marrow"],
        url=f"https://discord.com/events/1/{event_id}",
    )


def test_discord_twin_joins_its_site_event() -> None:
    twin = _discord_event(1, f"{SITE_URL}/competitions/7")
    other = _discord_event(2, "Ancient Prison")
    copy = _discord_event(3, f"{SITE_URL}/competitions/7")

    merged = merge_events([_site_event()], [twin, other, copy])

    assert [(event.kind, event.id) for event in merged] == [
        ("discord", "2"),
        ("competition", "7"),
    ]
    assert (merged[1].interested, merged[1].discord_url) == (3, twin.url)


@pytest.mark.parametrize(
    "change",
    [
        {"ends_at": START},
        {"channel_id": "940000000000000050"},
        {"location": None},
        {"name": ""},
        {"starts_at": datetime(2030, 1, 5, 19)},  # noqa: DTZ001
        {"host": "Oakheart"},
    ],
)
def test_bad_discord_event_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        DiscordEventBody(**{**BODY, **change})


async def test_voice_channels_leave_out_text(
    staff_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    channels = [
        {"id": "3", "name": "Raids", "type": 2, "position": 4},
        {"id": "1", "name": "general", "type": 0, "position": 0},
        {"id": "2", "name": "Town hall", "type": 13, "position": 1},
    ]
    monkeypatch.setattr("app.routers.calendar.channels._TOKEN", "token")
    monkeypatch.setattr("app.routers.calendar.channels._GUILD_ID", "1")
    monkeypatch.setattr(
        "app.services.discord_api.DiscordApiService.get_channels",
        AsyncMock(return_value=channels),
    )

    resp = await staff_client.get("/calendar/voice-channels")

    assert [channel["name"] for channel in resp.json()] == ["Town hall", "Raids"]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/calendar/voice-channels"),
        ("POST", "/calendar/discord-events"),
        ("PUT", "/calendar/discord-events/1"),
        ("DELETE", "/calendar/discord-events/1"),
        ("PUT", "/calendar/banners/competition/1"),
        ("DELETE", "/calendar/banners/competition/1"),
    ],
)
async def test_staff_routes_need_a_login(
    anon_client: AsyncClient, method: str, path: str
) -> None:
    assert (await anon_client.request(method, path)).status_code == 401

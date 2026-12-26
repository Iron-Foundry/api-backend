"""The voice channels staff can hold a Discord event in."""

from __future__ import annotations

import os
from typing import Any

import httpx2
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_current_user, get_session
from app.docs import responses
from app.services.discord_api import (
    CHANNEL_TYPE_STAGE,
    CHANNEL_TYPE_VOICE,
    DiscordApiService,
)
from app.services.page_permissions import user_has_page_permission

from .schemas import VoiceChannel

router = APIRouter(responses=responses.AUTHENTICATED)

_TOKEN = os.getenv("DISCORD_TOKEN", "")
_GUILD_ID = os.getenv("GUILD_ID", "")


async def _writes_events(
    current_user: dict[str, Any] = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    """The form creates and edits, so either permission opens the list."""
    user_id = int(current_user["sub"])
    for action in ("create", "edit"):
        if await user_has_page_permission(user_id, "calendar", action, session):
            return
    raise HTTPException(403, "Insufficient permissions")


def voice_channels(channels: list[dict[str, Any]]) -> list[VoiceChannel]:
    """The voice and stage channels, in the order Discord gives them."""
    kinds = (CHANNEL_TYPE_VOICE, CHANNEL_TYPE_STAGE)
    voices = [channel for channel in channels if channel["type"] in kinds]
    voices.sort(key=lambda channel: channel.get("position", 0))
    return [VoiceChannel(id=str(voice["id"]), name=voice["name"]) for voice in voices]


@router.get("/voice-channels", dependencies=[Depends(_writes_events)])
async def list_voice_channels() -> list[VoiceChannel]:
    """Return the voice and stage channels of the Discord server."""
    if not _TOKEN or not _GUILD_ID:
        raise HTTPException(503, "DISCORD_TOKEN or GUILD_ID not configured")
    try:
        channels = await DiscordApiService(_TOKEN).get_channels(_GUILD_ID)
    except httpx2.HTTPError as exc:
        raise HTTPException(502, "Discord did not return its channels.") from exc
    return voice_channels(channels)

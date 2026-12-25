"""Reads the staff's ranking config, with the default config in place of a broken one."""

from __future__ import annotations

from typing import Any

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Config

from .config import _DEFAULT_CONFIG, _GLOBAL_GUILD_ID, _RANKING_CONFIG_KEY
from .scoring import RankingConfig


def parse_config(stored: dict[str, Any] | None) -> RankingConfig:
    """The config of a version 2 value. Any other value gives the default config."""
    if not stored or stored.get("version") != 2:
        logger.warning("ranking_config missing or pre-v2 - using defaults")
        return _DEFAULT_CONFIG
    try:
        return RankingConfig.from_dict(stored)
    except (KeyError, ValueError, TypeError) as exc:
        logger.warning("ranking_config parse error: {} - using defaults", exc)
        return _DEFAULT_CONFIG


async def read_config(session: AsyncSession) -> RankingConfig:
    """The ranking config the staff saved."""
    stored = await session.scalar(
        select(Config.value).where(
            Config.guild_id == _GLOBAL_GUILD_ID, Config.key == _RANKING_CONFIG_KEY
        )
    )
    return parse_config(stored)

"""A signed ClanSocket batch, read one frame at a time.

The client's `read_destination_batch` parses the whole batch with its strict
models, so one frame they refuse (an `identity` without `sessionStart`, an event
type or account type the client does not know) loses every frame beside it.
"""

from __future__ import annotations

import hmac
import os
import time
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from fastapi import HTTPException
from loguru import logger
from osrsclans.destinations import (
    SIGNATURE_HEADER,
    TIMESTAMP_HEADER,
    TOLERANCE_SECONDS,
    batch_signature,
)
from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame
from pydantic import AliasPath, BaseModel, ConfigDict, Field, ValidationError


def clansocket_secret() -> str:
    """Return the secret OSRSClans signs each ClanSocket batch with.

    Raises `RuntimeError` when `CLANSOCKET_DESTINATION_SECRET` is unset, because
    the intake route cannot tell a real batch from a forged one without it.
    """
    secret = os.getenv("CLANSOCKET_DESTINATION_SECRET", "")
    if not secret:
        raise RuntimeError("CLANSOCKET_DESTINATION_SECRET is not set")
    return secret


class LooseIdentity(BaseModel):
    """The name an `identity` frame carries when the strict client model refuses it."""

    model_config = ConfigDict(extra="ignore")

    kind: Literal["identity"] = Field(validation_alias=AliasPath("data", "type"))
    account_hash: str = Field(
        validation_alias=AliasPath("data", "accountHash"), min_length=1
    )
    rsn: str = Field(
        validation_alias=AliasPath("data", "rsn"), min_length=1, max_length=64
    )
    received_at: datetime = Field(validation_alias="receivedAt")


class _BatchBody(BaseModel):
    model_config = ConfigDict(extra="ignore")

    events: list[Any]


@dataclass(frozen=True)
class ClansocketBatch:
    """The frames the client models read, and the names of refused `identity` frames."""

    frames: tuple[ClanSocketEventFrame, ...]
    loose_identities: tuple[LooseIdentity, ...]


def _check_signature(body: bytes, headers: Mapping[str, str], now: float) -> None:
    stamp = headers.get(TIMESTAMP_HEADER, "")
    if not stamp.isdigit() or abs(now - int(stamp)) > TOLERANCE_SECONDS:
        logger.warning("ClanSocket batch refused, timestamp {!r}", stamp)
        raise HTTPException(401, f"{TIMESTAMP_HEADER} is missing or too old.")
    expected = batch_signature(clansocket_secret(), int(stamp), body)
    if not hmac.compare_digest(headers.get(SIGNATURE_HEADER, ""), expected):
        logger.warning("ClanSocket batch refused, signature does not match")
        raise HTTPException(401, f"{SIGNATURE_HEADER} does not match the secret.")


def _loose_identity(raw: object) -> LooseIdentity | None:
    try:
        return LooseIdentity.model_validate(raw)
    except ValidationError:
        return None


def _frame_label(raw: object) -> str:
    if isinstance(raw, dict):
        return f"{raw.get('event')} {raw.get('id')}"
    return type(raw).__name__


def _read_frames(events: list[Any]) -> ClansocketBatch:
    frames: list[ClanSocketEventFrame] = []
    loose: list[LooseIdentity] = []
    for raw in events:
        try:
            frames.append(ClanSocketEventFrame.from_dict(raw))
        except (KeyError, TypeError, ValueError) as exc:
            # The client models raise these for a frame outside their schema.
            name = _loose_identity(raw)
            if name is not None:
                loose.append(name)
            kept = ", its name kept" if name else ""
            logger.warning(
                "ClanSocket frame {} skipped{}: {!r}", _frame_label(raw), kept, exc
            )
    return ClansocketBatch(tuple(frames), tuple(loose))


def signed_batch(
    body: bytes, headers: Mapping[str, str], now: float | None = None
) -> ClansocketBatch:
    """The batch after its signature is checked; 401 or 422 when it fails.

    A frame the client models refuse is logged and skipped. The rest still count.
    """
    _check_signature(body, headers, time.time() if now is None else now)
    try:
        events = _BatchBody.model_validate_json(body).events
    except ValidationError as exc:
        logger.warning("ClanSocket batch refused, no events list: {}", exc)
        raise HTTPException(422, "The body is not a ClanSocket batch.") from exc
    return _read_frames(events)

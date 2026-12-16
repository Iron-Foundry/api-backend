"""The RSN a ClanSocket frame's `member` object names, when OSRSClans knows one."""

from __future__ import annotations

from loguru import logger
from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class FrameMember(BaseModel):
    """The `member` object OSRSClans 1.15.7 puts beside `accountHash` on a frame.

    The 1.15.7 client does not declare it, so it arrives in the frame's
    `additional_properties`. A null `member` means OSRSClans names no one: it
    knows no name, or the member hides their presence.
    """

    model_config = ConfigDict(extra="ignore")

    rsn: str = Field(min_length=1, max_length=64)


def frame_member_rsn(frame: ClanSocketEventFrame) -> str | None:
    raw = frame.additional_properties.get("member")
    if raw is None:
        return None
    try:
        return FrameMember.model_validate(raw).rsn
    except ValidationError as exc:
        # A bad member must not drop the batch; the frame still counts by its hash.
        logger.warning("ClanSocket frame {} has a bad member: {}", frame.id, exc)
        return None

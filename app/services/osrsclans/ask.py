"""One OSRSClans query: the ask that sends it, its cache key, and its answer as JSON."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from typing import Any, ClassVar, Protocol
from urllib.parse import urlencode

from osrsclans import AsyncClient

# Change the prefix when a cached model gains a required field: an older copy
# fails validation until it expires.
_CACHE_PREFIX = "osrsclans:2:"


class WireModel(Protocol):
    """An OSRSClans client model, which writes its camelCase answer back out."""

    def to_dict(self) -> dict[str, Any]: ...


class OsrsClansAsk(Protocol):
    """A frozen dataclass of one query: its filters, and the client call that sends it."""

    __dataclass_fields__: ClassVar[dict[str, Any]]

    async def send(self, api: AsyncClient) -> WireModel | Sequence[WireModel]: ...


def cache_key(ask: OsrsClansAsk) -> str:
    """Return the Valkey key of one query, the same for the same filters."""
    filters = sorted((k, str(v)) for k, v in asdict(ask).items() if v is not None)
    return f"{_CACHE_PREFIX}{type(ask).__name__}?{urlencode(filters)}"


def wire_answer(answer: WireModel | Sequence[WireModel]) -> Any:
    """Return a client answer as the camelCase JSON value OSRSClans sent."""
    if isinstance(answer, Sequence):
        return [model.to_dict() for model in answer]
    return answer.to_dict()

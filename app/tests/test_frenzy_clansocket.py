from __future__ import annotations

import os
from collections.abc import Callable
from unittest.mock import MagicMock

import pytest
from httpx2 import AsyncClient
from osrsclans.destinations import (
    DELIVERY_HEADER,
    SIGNATURE_HEADER,
    TIMESTAMP_HEADER,
    batch_signature,
)

from app.tests._clansocket_shapes import identity_frame, signed_request

URL = "/frenzy/clansocket/batches"


def _wrong_secret(body: bytes, headers: dict[str, str]) -> tuple[bytes, dict[str, str]]:
    return signed_request([identity_frame("Iron Ada")], "d-1", signing_key="oscw_other")


def _stale(body: bytes, headers: dict[str, str]) -> tuple[bytes, dict[str, str]]:
    return body, {**headers, TIMESTAMP_HEADER: "1700000000"}


def _no_delivery(body: bytes, headers: dict[str, str]) -> tuple[bytes, dict[str, str]]:
    return body, {k: v for k, v in headers.items() if k != DELIVERY_HEADER}


def _not_a_batch(body: bytes, headers: dict[str, str]) -> tuple[bytes, dict[str, str]]:
    raw = b'{"frames":[]}'
    secret = os.environ["CLANSOCKET_DESTINATION_SECRET"]
    signature = batch_signature(secret, int(headers[TIMESTAMP_HEADER]), raw)
    return raw, {**headers, SIGNATURE_HEADER: signature}


@pytest.mark.parametrize(
    ("tamper", "status"),
    [(_wrong_secret, 401), (_stale, 401), (_no_delivery, 400), (_not_a_batch, 422)],
)
async def test_unsigned_or_malformed_batch_is_refused(
    anon_client: AsyncClient,
    mock_session: MagicMock,
    tamper: Callable[[bytes, dict[str, str]], tuple[bytes, dict[str, str]]],
    status: int,
) -> None:
    body, headers = tamper(*signed_request([identity_frame("Iron Ada")], "d-1"))

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.status_code == status, resp.text
    mock_session.commit.assert_not_awaited()

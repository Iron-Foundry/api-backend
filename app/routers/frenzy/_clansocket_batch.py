from __future__ import annotations

import os
from collections.abc import Mapping

from fastapi import HTTPException
from osrsclans.destinations import SignatureMismatch, read_destination_batch
from osrsclans.models.destination_batch import DestinationBatch


def clansocket_secret() -> str:
    """Return the secret OSRSClans signs each ClanSocket batch with.

    Raises `RuntimeError` when `CLANSOCKET_DESTINATION_SECRET` is unset, because
    the intake route cannot tell a real batch from a forged one without it.
    """
    secret = os.getenv("CLANSOCKET_DESTINATION_SECRET", "")
    if not secret:
        raise RuntimeError("CLANSOCKET_DESTINATION_SECRET is not set")
    return secret


def signed_batch(body: bytes, headers: Mapping[str, str]) -> DestinationBatch:
    """The batch after its signature is checked; 401 or 422 when it fails."""
    try:
        return read_destination_batch(body, headers, clansocket_secret())
    except SignatureMismatch as exc:
        raise HTTPException(401, str(exc)) from exc
    except (KeyError, TypeError, ValueError) as exc:
        # The client models raise these for a body that is not a ClanSocket batch.
        raise HTTPException(422, "The body is not a ClanSocket batch.") from exc

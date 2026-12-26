"""Write an uploaded file with its asset row, and delete both."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Asset
from app.services.asset_thumbnails import purge_thumbnails

from . import _shared


def store_asset(
    session: AsyncSession, data: bytes, name: str, content_type: str, uploaded_by: int
) -> Asset:
    """Save the file and add its row. The caller commits."""
    _shared.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4()}{Path(name).suffix.lower()}"
    (_shared.UPLOAD_DIR / stored_name).write_bytes(data)
    asset = Asset(
        filename=stored_name,
        original_name=name,
        content_type=content_type,
        size_bytes=len(data),
        uploaded_by=uploaded_by,
        created_at=datetime.now(UTC),
    )
    session.add(asset)
    return asset


async def remove_asset(session: AsyncSession, asset: Asset) -> None:
    """Delete the file, its thumbnails and its row. The caller commits."""
    (_shared.UPLOAD_DIR / asset.filename).unlink(missing_ok=True)
    purge_thumbnails(_shared.UPLOAD_DIR, asset.filename)
    await session.delete(asset)

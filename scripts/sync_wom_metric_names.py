"""Show, or write, the wom_metric_names changes the pinned sources give.

api-backend fills the table itself at start (`startup_sync.py`). This script is
for a local look at the changes a new pin brings.

Usage:
    DATABASE_URL=... uv run python scripts/sync_wom_metric_names.py [--dry-run]
"""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.services.wom_metric_names.startup_sync import PIN, planned_rows
from app.services.wom_metric_names.store import (
    row_changes,
    stored_rows,
    write_rows,
)


async def run(dry_run: bool) -> None:
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL environment variable is not set")
    print(f"Sources: {PIN}")
    planned = await planned_rows()
    engine = create_async_engine(url)
    try:
        async with AsyncSession(engine) as session:
            changes = row_changes(await stored_rows(session), planned)
            print("\n".join(changes) or "No changes.")
            print(f"{len(planned)} metrics, {len(changes)} changes")
            if dry_run:
                print("Dry run: nothing written.")
                return
            await write_rows(session, planned, datetime.now(UTC))
            await session.commit()
            print("Written.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run("--dry-run" in sys.argv))

"""Fill the wom_metric_names table from the pinned WOM and RuneLite sources.

Usage:
    DATABASE_URL=... uv run python scripts/sync_wom_metric_names.py [--dry-run]

A dry run prints the changes and writes nothing.
"""

from __future__ import annotations

import asyncio
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.services.wom_metric_names.matching import metric_rows
from app.services.wom_metric_names.runelite_source import (
    boss_aliases,
    skill_aliases,
)
from app.services.wom_metric_names.sources import (
    RUNELITE_TAG,
    WOM_COMMIT,
    fetch_sources,
)
from app.services.wom_metric_names.store import (
    row_changes,
    stored_rows,
    write_rows,
)
from app.services.wom_metric_names.wom_source import wom_metric_names


async def run(dry_run: bool) -> None:
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL environment variable is not set")
    print(f"Sources: WOM {WOM_COMMIT[:12]}, RuneLite {RUNELITE_TAG}")
    sources = await fetch_sources()
    planned = metric_rows(
        wom_metric_names(sources.wom_enum, sources.wom_names),
        boss_aliases(sources.runelite),
        skill_aliases(sources.runelite),
    )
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

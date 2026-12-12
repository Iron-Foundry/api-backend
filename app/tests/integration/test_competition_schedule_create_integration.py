"""A scheduled run stores the id of the WOM competition it creates, against the real database."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.db.models import CompetitionSchedule, ScheduledCompetitionRun
from app.services.competition_schedule import CompetitionScheduleService
from app.services.http import WiseOldManHandler

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("_truncate")]

# WOM answers a create with the competition nested under "competition".
CREATED = {"competition": {"id": 7, "title": "Smithing SOTW"}, "verificationCode": "x"}


async def test_run_stores_the_created_competition_id(seed_engine: AsyncEngine) -> None:
    now = datetime.now(UTC)
    service = CompetitionScheduleService(None, MagicMock(), 9403, "key")
    # The service's sessions come from app.db's factory, which keeps objects on commit.
    async with AsyncSession(seed_engine, expire_on_commit=False) as session:
        sched = CompetitionSchedule(
            name="SOTW",
            poll_channel_id=1,
            results_channel_id=2,
            poll_duration_hours=24,
            competition_duration_hours=168,
            recurrence_days=7,
            title_template="{metric} Competition",
            created_at=now,
            updated_at=now,
        )
        session.add(sched)
        await session.flush()
        run = ScheduledCompetitionRun(
            schedule_id=sched.id,
            status="competition_pending",
            winning_metric="smithing",
            created_at=now,
            updated_at=now,
        )
        session.add(run)
        await session.flush()

        with patch.object(
            WiseOldManHandler, "create_competition", AsyncMock(return_value=CREATED)
        ):
            await service._create_wom_competition(session, run)

        assert (run.status, run.wom_competition_id) == ("competition_active", 7)

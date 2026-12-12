"""The run steps of the competition schedule: create a run's WOM competition, refund a run."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.competition_schedule import ScheduledCompetitionRun
from app.services.competitions import CreateCompetitionInput, create_competition

from ._state import ScheduleState, now_utc, schedule_of
from .ballot_tokens import refund_run
from .repository import update_run


def created_competition_id(result: dict[str, Any]) -> int:
    """The new competition's id: WOM nests it under `competition` in a create answer."""
    return int(result["competition"]["id"])


class RunSteps(ScheduleState):
    async def _create_wom_competition(
        self, session: AsyncSession, run: ScheduledCompetitionRun
    ) -> None:
        if run.wom_competition_id is not None:
            await update_run(session, run, status="competition_active")
            return

        sched = await schedule_of(session, run)
        if not sched:
            await update_run(
                session, run, status="error", error_detail="schedule not found"
            )
            return

        now = now_utc()
        ends_at = now + timedelta(hours=sched.competition_duration_hours)
        metric = run.winning_metric or "overall"
        title = sched.title_template.replace(
            "{metric}", metric.replace("_", " ").title()
        )

        try:
            data = CreateCompetitionInput(
                title=title,
                metric=metric,
                starts_at=now,
                ends_at=ends_at,
                type="classic",
            )
            result = await create_competition(
                data,
                group_id=self._group_id,
                group_key=self._group_key,
                api_key=self._api_key,
                discord_contact=self._discord_contact,
            )
            wom_id = created_competition_id(result)
            await update_run(
                session,
                run,
                status="competition_active",
                wom_competition_id=wom_id,
                competition_title=title,
                competition_starts_at=now,
                competition_ends_at=ends_at,
            )
            # Commit immediately - WOM comp exists; don't let an unrelated tick
            # failure in the same transaction roll this back and lose the link.
            await session.commit()
            logger.info(
                "CompetitionScheduleService: created WOM comp {} for run {}",
                wom_id,
                run.id,
            )
        except Exception as exc:
            logger.error(
                "CompetitionScheduleService: WOM comp creation failed for run {}: {}",
                run.id,
                exc,
            )
            await update_run(session, run, status="error", error_detail=str(exc))
            await session.commit()

    async def _refund_run(
        self, session: AsyncSession, run: ScheduledCompetitionRun
    ) -> None:
        sched = await schedule_of(session, run)
        refunded = await refund_run(session, run, sched)
        if refunded:
            logger.info(
                "CompetitionScheduleService: refunded {} voters for run {}",
                refunded,
                run.id,
            )

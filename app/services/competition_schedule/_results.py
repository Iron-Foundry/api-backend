"""The results step of the competition schedule: rank a finished run, award it, announce it."""

from __future__ import annotations

import json
from typing import Any

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.competition_schedule import ScheduledCompetitionRun
from app.services.http import WiseOldManHandler, WomPriority
from app.services.http.wom_progress import ranked_gained

from ._state import CH_ANNOUNCE, ScheduleState, now_utc, schedule_of
from .awards import process_run_awards
from .ballot_tokens import resolve_token_config
from .repository import update_run


class ResultSteps(ScheduleState):
    async def _announce_results(
        self, session: AsyncSession, run: ScheduledCompetitionRun
    ) -> None:
        sched = await schedule_of(session, run)

        top_results: list[dict[str, Any]] = []
        participations: list[dict[str, Any]] = []
        if run.wom_competition_id:
            try:
                async with WiseOldManHandler(
                    api_key=self._api_key,
                    discord_contact=self._discord_contact,
                    priority=WomPriority.NORMAL,
                ) as wom:
                    details = await wom.get_competition_details(run.wom_competition_id)
                participations = details.get("participations", [])
                participations.sort(key=ranked_gained, reverse=True)
                for rank, p in enumerate(participations[:10], 1):
                    top_results.append(
                        {
                            "rank": rank,
                            "rsn": p.get("player", {}).get("displayName", "?"),
                            "gained": ranked_gained(p),
                        }
                    )
            except Exception as exc:
                logger.warning(
                    "CompetitionScheduleService: could not fetch results for run {}: {}",
                    run.id,
                    exc,
                )

        awards_summary: dict[str, Any] = {"recipients": 0, "total": 0}
        if participations and run.tokens_awarded_at is None:
            config = await resolve_token_config(session, sched)
            awards_summary = await process_run_awards(
                session, run.id, participations, config
            )
            await update_run(session, run, tokens_awarded_at=now_utc())

        payload = json.dumps(
            {
                "run_id": run.id,
                "results_channel_id": sched.results_channel_id if sched else None,
                "competition_title": run.competition_title or "Competition",
                "metric": run.winning_metric or "overall",
                "wom_competition_id": run.wom_competition_id,
                "top_results": top_results,
                "token_awards": awards_summary,
            }
        )
        await self._valkey.publish(CH_ANNOUNCE, payload)
        await update_run(session, run, status="results_announced")
        logger.info("CompetitionScheduleService: announced results for run {}", run.id)

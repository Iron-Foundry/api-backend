"""Build the Wise Old Man stats of all players of one event, one group request a metric and window.

A player outside the clan's WOM group gets no record.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any

from loguru import logger

from app.db.models import FrenzyEvent, FrenzyTemplate
from app.routers.frenzy._event_players import EventPlayer
from app.services.http import WiseOldManHandler

from .stats import (
    card_kc,
    card_metrics,
    day_window,
    event_days,
    luck,
    per_day,
    points_per_day,
)

Window = tuple[datetime, datetime]
Gains = dict[tuple[str, Window], dict[str, dict[str, Any]]]


def wom_key(rsn: str) -> str:
    """A name as Wise Old Man stores its username: lower case, spaces for - and _."""
    return rsn.lower().replace("_", " ").replace("-", " ")


def _sources(template: FrenzyTemplate) -> list[dict[str, Any]]:
    return [s for t in (template.tiers or {}).values() for s in t.get("sources", [])]


async def _fetch(
    wom: WiseOldManHandler, group_id: int, asks: list[tuple[str, Window]]
) -> Gains:
    gains: Gains = {}
    for n, (metric, window) in enumerate(asks, start=1):
        rows = await wom.get_group_gains(group_id, metric, *window)
        gains[(metric, window)] = {r["player"]["username"]: r["data"] for r in rows}
        if n % 10 == 0:
            logger.info("frenzy player cards: {} of {} WOM gains read", n, len(asks))
    return gains


def _record(
    player: EventPlayer,
    hiscore: dict[str, Any],
    gains: Gains,
    event: Window,
    days: list[Window],
    before: Window,
    sources: list[dict[str, Any]],
) -> dict[str, Any]:
    name = wom_key(player.rsn)

    def got(metric: str, window: Window = event) -> dict[str, Any]:
        return gains.get((metric, window), {}).get(name) or {}

    def daily(metric: str) -> list[float]:
        start = got(metric, before).get("end", got(metric).get("start", 0.0))
        return per_day(start, [got(metric, d).get("end") for d in days])

    ehb = got("ehb").get("gained", 0.0)
    overall = hiscore["data"]["data"]["skills"]["overall"]
    stamps = [d[0].date() for d in days]
    points = points_per_day(player.gains, stamps)
    top = [c["name"] for c in player.cards()[:3]]
    return {
        "days": [
            {"day": d.isoformat(), "points": p, "ehb": b, "ehp": h}
            for d, p, b, h in zip(
                stamps, points, daily("ehb"), daily("ehp"), strict=True
            )
        ],
        "event": {
            "ehb": round(ehb, 1),
            "ehp": round(got("ehp").get("gained", 0.0), 1),
            "xp": round(got("overall").get("gained", 0)),
        },
        "account": {
            "type": hiscore["player"]["type"],
            "level": overall["level"],
            "xp": overall["experience"],
            "ehb": round(hiscore["player"]["ehb"], 1),
            "ehp": round(hiscore["player"]["ehp"], 1),
        },
        "cards": card_kc(
            top, {s["name"]: s for s in sources}, lambda m: got(m).get("end")
        ),
        "luck": luck(sources, lambda m: got(m).get("gained"), player.drops),
        "points_per_ehb": round(player.total / ehb) if ehb > 0 else None,
    }


async def build_stats(
    wom: WiseOldManHandler,
    group_id: int,
    event: FrenzyEvent,
    template: FrenzyTemplate,
    players: Sequence[EventPlayer],
) -> dict[str, dict[str, Any]]:
    """Each player's stats by RSN. Raises when WOM answers no hiscores or an error."""
    if event.starts_at is None or event.ends_at is None:
        return {}
    window: Window = (event.starts_at, event.ends_at)
    stamps = event_days(*window)
    days = [day_window(d) for d in stamps]
    before: Window = (days[0][0] - timedelta(days=3), days[0][0])
    sources = _sources(template)
    metrics = sorted(
        {m for s in sources for m in card_metrics(s)} | {"ehb", "ehp", "overall"}
    )
    asks = [(m, window) for m in metrics]
    asks += [(m, w) for m in ("ehb", "ehp") for w in [before, *days]]
    hiscores = {
        r["player"]["username"]: r for r in await wom.get_group_bulk_hiscores(group_id)
    }
    if not hiscores:
        raise RuntimeError("Wise Old Man answered no group hiscores")
    gains = await _fetch(wom, group_id, asks)
    out = {
        p.rsn: _record(
            p, hiscores[wom_key(p.rsn)], gains, window, days, before, sources
        )
        for p in players
        if wom_key(p.rsn) in hiscores
    }
    logger.info(
        "frenzy player cards: stats for {} of {} players", len(out), len(players)
    )
    return out

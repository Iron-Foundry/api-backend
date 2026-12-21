"""The Wise Old Man stats of one player card, from the group gains of the event window.

Event days are calendar days in Europe/Stockholm. A day's EHB or EHP gain is its last
value less the last value before it, so a day with no WOM update shows 0 and its gain
lands on the day of the next update. Luck is the card drops a player got against the
drops their event kills should give, each item 1 in its `drop_denom`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.routers.frenzy._wom_metrics import metrics_for

ZONE = ZoneInfo("Europe/Stockholm")
Metric = Callable[[str], float | None]


def event_days(start: datetime, end: datetime) -> list[date]:
    first, last = start.astimezone(ZONE).date(), end.astimezone(ZONE).date()
    return [first + timedelta(days=n) for n in range((last - first).days + 1)]


def day_window(day: date) -> tuple[datetime, datetime]:
    """The start and the end of one Stockholm calendar day."""
    start = datetime.combine(day, time(), ZONE)
    return start, start + timedelta(days=1)


def per_day(before: float, ends: Iterable[float | None]) -> list[float]:
    """Each day's gain; `before` is the last value before the first day, None a day with no update."""
    out, last = [], before
    for value in ends:
        current = last if value is None else value
        out.append(round(max(0.0, current - last), 1))
        last = current
    return out


def points_per_day(
    gains: Iterable[tuple[datetime, float]], days: list[date]
) -> list[int]:
    totals = dict.fromkeys(days, 0.0)
    for at, pts in gains:
        day = at.astimezone(ZONE).date()
        if day in totals:
            totals[day] += pts
    return [round(totals[d]) for d in days]


def card_metrics(source: dict[str, Any]) -> tuple[str, ...]:
    """The WOM metrics of a card: its own name's, else the first of its game sources'."""
    for name in [source.get("name", ""), *source.get("game_sources", [])]:
        if found := metrics_for(name):
            return found
    return ()


def luck(
    sources: Iterable[dict[str, Any]], kills: Metric, drops: dict[str, int]
) -> dict[str, Any]:
    """Drops against the drops the event kills should give; ratio None with no kills."""
    expected, actual = 0.0, 0
    for source in sources:
        metrics = card_metrics(source)
        if not metrics:
            continue
        killed = sum(kills(m) or 0 for m in metrics)
        odds = sum(
            1 / i["drop_denom"] for i in source.get("items", []) if i.get("drop_denom")
        )
        expected += max(0.0, killed) * odds
        actual += drops.get(source.get("name", ""), 0)
    ratio = round(actual / expected, 2) if expected else None
    return {"drops": actual, "expected": round(expected, 2), "ratio": ratio}


def card_kc(
    cards: Iterable[str], sources: dict[str, dict[str, Any]], end: Metric
) -> list[dict[str, Any]]:
    """The kill count at the event end of each card's bosses, None without a WOM metric."""
    out = []
    for card in cards:
        metrics = card_metrics(sources.get(card, {"name": card}))
        known = [max(0.0, v) for m in metrics if (v := end(m)) is not None]
        out.append({"card": card, "kc": round(sum(known)) if known else None})
    return out

"""Competition ids for WOM tests that share one Valkey."""

from __future__ import annotations

import time


def fresh_comp_id() -> int:
    """A competition id no earlier test used, so its 30-minute read gap is free.

    It fits `frenzy_events.wom_comp_id`, a 32-bit integer.
    """
    return time.time_ns() // 1000 % 2_000_000_000

"""Frenzy game chat lines through OSRSClans: accepted to the clan, held and rejected to the player."""

from __future__ import annotations

from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.tests._clansocket_shapes import ACCOUNT_HASH, identity_frame, signed_request
from app.tests.integration._frenzy_clansocket_seed import DROP, URL, seed_team
from app.tests.integration._osrsclans_broadcast_capture import (
    capture_broadcasts,
    seed_account,
)

pytestmark = pytest.mark.integration

BEARER = "Bearer api-test-clan-token"
HEAD = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Vorkath's head"}


def _line(message: str, account_hash: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"message": message, "authorization": BEARER}
    return {**body, "accountHash": account_hash} if account_hash else body


async def test_drop_lines_reach_clan_or_player(
    anon_client: AsyncClient, seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent = capture_broadcasts(monkeypatch)
    await seed_team(seed_engine, ["clansocket"])
    body, headers = signed_request([identity_frame("Iron Ada"), DROP], "d-lines")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.is_success, resp.text
    assert sorted(sent, key=lambda s: s["message"]) == [
        _line(
            "Frenzy: Iron Ada - Submission for Vorkath's head from Vorkath auto accepted"
        ),
        _line(
            "Frenzy: Submission for Tanzanite fang from Vorkath held for manual review by staff",
            ACCOUNT_HASH,
        ),
    ]


async def _pending(staff: AsyncClient, event_id: int, team_id: int) -> str:
    created = await staff.post(
        f"/frenzy/events/{event_id}/submissions",
        json={
            "discord_user_id": 900_001,
            "player_rsn": "Iron Ada",
            "source": "web",
            "submission_type": "item",
            "payload": {"team_id": team_id, **HEAD},
        },
    )
    assert created.status_code == 201, created.text
    return f"/frenzy/events/{event_id}/submissions/{created.json()['id']}"


@pytest.mark.parametrize(
    ("review", "hash_known", "lines"),
    [
        (
            {"status": "approved"},
            False,
            [
                _line(
                    "Frenzy: Iron Ada - Submission for Vorkath's head from Vorkath approved by staff"
                )
            ],
        ),
        (
            {"status": "rejected", "review_notes": "No kill count."},
            True,
            [
                _line(
                    "Frenzy: Submission for Vorkath's head from Vorkath rejected by staff: No kill count.",
                    "hash-ada",
                )
            ],
        ),
        ({"status": "rejected", "review_notes": "No kill count."}, False, []),
    ],
)
async def test_review_line_follows_the_decision(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
    review: dict[str, str],
    hash_known: bool,
    lines: list[dict[str, Any]],
) -> None:
    sent = capture_broadcasts(monkeypatch)
    url = await _pending(staff_client, *await seed_team(seed_engine, []))
    if hash_known:
        await seed_account(seed_engine, "hash-ada", "iron ada")

    resp = await staff_client.patch(url, json=review)

    assert resp.is_success, resp.text
    assert sent == lines

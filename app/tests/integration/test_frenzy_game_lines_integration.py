"""Frenzy game chat lines through OSRSClans: accepted to the clan, held and rejected to the player."""

from __future__ import annotations

from typing import Any

import pytest
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.tests._clansocket_shapes import (
    ACCOUNT_HASH,
    identity_frame,
    loot_frame,
    signed_request,
)
from app.tests.integration._frenzy_clansocket_seed import DROP, URL, seed_team
from app.tests.integration._osrsclans_broadcast_capture import (
    capture_broadcasts,
    seed_account,
)

pytestmark = pytest.mark.integration

BEARER = "Bearer api-test-clan-token"
HEAD = {"tier": "Tier 1", "source_name": "Vorkath", "item_name": "Vorkath's head"}
SENDER = "<col=c95f00>Frenzy:</col>"
HELD = "<col=a86a00>held for manual review by staff</col>"
ACCEPTED = "<col=2f8f37>auto accepted</col>"
NO_POINTS = "(<col=ffffff>+0 points</col>)"
PICKAXE = loot_frame("Vorkath", [(11920, "Dragon pickaxe", 1)])
VORKATH_FRENZY = f"{SENDER} Anvil finished Frenzy on Vorkath (Tier 1)"
WHO = "Iron Ada (<col=2f8f37>Anvil</col>) -"


def _line(message: str, account_hash: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"message": message, "authorization": BEARER}
    return {**body, "accountHash": account_hash} if account_hash else body


async def test_drop_lines_reach_clan_or_player(
    anon_client: AsyncClient, seed_engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent = capture_broadcasts(monkeypatch)
    await seed_team(seed_engine, ["clansocket"])
    frames = [identity_frame("Iron Ada"), DROP, PICKAXE]
    body, headers = signed_request(frames, "d-lines")

    resp = await anon_client.post(URL, content=body, headers=headers)

    assert resp.is_success, resp.text
    assert sorted(sent, key=lambda s: s["message"]) == [
        _line(VORKATH_FRENZY),
        _line(
            f"{SENDER} {WHO} Submission for Tanzanite fang from Vorkath "
            f"{ACCEPTED} {NO_POINTS}"
        ),
        _line(
            f"{SENDER} {WHO} Submission for Vorkath's head from Vorkath "
            f"{ACCEPTED} {NO_POINTS}"
        ),
        _line(
            f"{SENDER} Submission for Dragon pickaxe from Vorkath {HELD}", ACCOUNT_HASH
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


REJECTED = {"status": "rejected", "review_notes": "No kill count."}


def _rejected_line(account_hash: str) -> dict[str, Any]:
    return _line(
        f"{SENDER} Submission for Vorkath's head from Vorkath "
        "<col=c81e1e>rejected by staff:</col> No kill count.",
        account_hash,
    )


@pytest.mark.parametrize(
    ("review", "hash_known", "proven", "lines"),
    [
        (
            {"status": "approved"},
            False,
            {},
            [
                _line(
                    f"{SENDER} {WHO} Submission for Vorkath's head from Vorkath "
                    f"<col=2f8f37>approved by staff</col> {NO_POINTS}"
                ),
                _line(VORKATH_FRENZY),
            ],
        ),
        (REJECTED, True, {}, [_rejected_line("hash-ada")]),
        (REJECTED, False, {"hash-proven": "IRON ADA"}, [_rejected_line("hash-proven")]),
        (REJECTED, False, {}, []),
    ],
)
async def test_review_line_follows_the_decision(
    staff_client: AsyncClient,
    seed_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
    review: dict[str, str],
    hash_known: bool,
    proven: dict[str, str],
    lines: list[dict[str, Any]],
) -> None:
    sent = capture_broadcasts(monkeypatch, proven)
    url = await _pending(staff_client, *await seed_team(seed_engine, []))
    if hash_known:
        await seed_account(seed_engine, "hash-ada", "iron ada")

    resp = await staff_client.patch(url, json=review)

    assert resp.is_success, resp.text
    assert sent == lines

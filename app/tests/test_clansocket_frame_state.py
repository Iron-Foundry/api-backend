from __future__ import annotations

import json
from typing import Any

from osrsclans.models.clan_socket_event_frame import ClanSocketEventFrame

from app.services.clansocket.online import online_accounts
from app.services.clansocket.recent_frames import recent_entries
from app.tests._clansocket_shapes import (
    ACCOUNT_HASH,
    RECEIVED_AT,
    identity_frame,
    loot_frame,
    member,
)


def _login(
    account_hash: str, state: str, named: dict[str, Any] | None
) -> dict[str, Any]:
    return {
        "member": named,
        "event": "login_state",
        "id": f"evt-login-{account_hash}-{state}",
        "accountHash": account_hash,
        "receivedAt": RECEIVED_AT,
        "data": {"type": "login_state", "state": state},
    }


def _frames(raw: list[dict[str, Any]]) -> list[ClanSocketEventFrame]:
    return [ClanSocketEventFrame.from_dict(frame) for frame in raw]


def test_logins_name_members_and_keep_hidden_ones() -> None:
    frames = _frames(
        [
            _login("1", "LOGGED_IN", member("Iron Ada")),
            _login("2", "LOGGED_IN", None),
            _login("3", "LOGIN_SCREEN", member("Gone Gary")),
        ]
    )

    assert online_accounts(frames) == {"1": "Iron Ada", "2": ""}


def test_identity_counts_a_connected_member() -> None:
    # A client re-sends `identity` every 800 ticks while logged in, and `login_state`
    # only when the state changes, so a member logged in for hours sends identities.
    named = identity_frame("Iron Ada") | {"member": member("Iron Ada")}
    hidden = identity_frame("Hidden Hal") | {"accountHash": "9", "member": None}

    assert online_accounts(_frames([named, hidden])) == {
        ACCOUNT_HASH: "Iron Ada",
        "9": "",
    }


def test_recent_loot_is_keyed_by_the_member() -> None:
    named = loot_frame(
        "Vorkath", [(11286, "Draconic visage", 1)], member("Iron\xa0Ada")
    )
    unnamed = loot_frame("Zulrah", [(12922, "Tanzanite fang", 1)])

    entries = recent_entries(_frames([named, unnamed]), {ACCOUNT_HASH: "Stored Name"})

    assert [key for key, _ in entries] == [
        "foundry:clansocket:recent:loot:iron ada",
        "foundry:clansocket:recent:loot:stored name",
    ]
    assert json.loads(entries[0][1])["source"] == "Vorkath"

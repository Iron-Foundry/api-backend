"""A boss card takes its fighting NPC's idle animation, or the NPC at rest without one.

The answers copy the live OSRSClans shapes of `/osrs/npcs/lookup` and
`/osrs/npcs/{id}/models`, read 2026-12-21.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import httpx2
import pytest

from app.services.frenzy_player_cards.models_lookup import boss_models
from app.services.osrsclans import client

API = "https://osrsclans.cc/api/v1/osrs/npcs"


def _npc(
    npc_id: int, name: str, actions: list[str | None] | None, level: int
) -> dict[str, Any]:
    return {
        "id": npc_id,
        "name": name,
        "combatLevel": level,
        "size": 7,
        "category": None,
        "interactable": True,
        "minimapVisible": True,
        "actions": actions,
        "transformVarbit": None,
        "transformVarp": None,
        "transformIds": None,
    }


def _listing(npc_id: int, animations: list[tuple[int, str]]) -> dict[str, Any]:
    sequences = [a for a, _ in animations] or [None]
    files = [
        {
            "shape": 0,
            "sequenceId": s,
            "part": "game",
            "bytes": 1000,
            "address": f"{API}/{npc_id}{'' if s is None else f'/animations/{s}'}.glb?v=1",
        }
        for s in sequences
    ]
    return {
        "kind": "npcs",
        "id": npc_id,
        "name": "npc",
        "shapes": [0],
        "animations": [{"id": a, "name": n} for a, n in animations],
        "files": files,
    }


LOOKUP = [
    {
        "name": "Vorkath",
        "total": 2,
        "matches": [
            _npc(8059, "Vorkath", ["Poke", None, None, None, None], 0),
            _npc(8061, "Vorkath", [None, "Attack", None, None, None], 732),
        ],
    },
    {
        "name": "Blood Moon",
        "total": 1,
        "matches": [_npc(13011, "Blood Moon", [None, "Attack", None, None, None], 329)],
    },
]
LISTINGS = {
    8061: _listing(8061, [(7947, "Ds2 vorkath walk"), (7948, "Ds2 vorkath idle")]),
    13011: _listing(13011, []),
}


async def test_card_takes_idle_or_rest_model(
    mock_valkey: AsyncMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []

    async def answer(request: httpx2.Request) -> httpx2.Response:
        asked.append(request.url.path)
        if request.url.path.endswith("/lookup"):
            return httpx2.Response(200, json=LOOKUP)
        npc_id = int(request.url.path.split("/")[-2])
        return httpx2.Response(200, json=LISTINGS[npc_id])

    monkeypatch.setattr(client, "_transport", httpx2.MockTransport(answer))

    models = await boss_models(mock_valkey, ["Vorkath", "Moons of Peril"])

    assert models == {
        "Vorkath": f"{API}/8061/animations/7948.glb?v=1",
        "Moons of Peril": f"{API}/13011.glb?v=1",
    }
    assert "/api/v1/osrs/npcs/8059/models" not in asked

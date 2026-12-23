"""`/reference/leaderboard-models`: gear by rank, bosses by name, one copy a day."""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import httpx2
import pytest
from httpx2 import AsyncClient

from app.services.leaderboard_models import CACHE_KEY
from app.services.osrsclans import client
from app.tests._osrsclans_shapes import item, npc

NPCS = "https://osrsclans.cc/api/v1/osrs/npcs"


def _lookup(path: str, names: list[str]) -> list[dict[str, Any]]:
    if "/items/" in path:
        return [
            {
                "name": name,
                "total": 1,
                "matches": [item(id=100 + i, name=name, equipSlot=3)],
            }
            for i, name in enumerate(names)
        ]
    return [
        {
            "name": name,
            "total": 1,
            "matches": [npc(id=7540, name=name)] if name == "Tekton" else [],
        }
        for name in names
    ]


def _listing() -> dict[str, Any]:
    file = {
        "shape": 0,
        "sequenceId": 7473,
        "part": "game",
        "bytes": 1000,
        "address": f"{NPCS}/7540/animations/7473.glb",
    }
    return {
        "kind": "npcs",
        "id": 7540,
        "name": "Tekton",
        "shapes": [0],
        "animations": [{"id": 7473, "name": "Tekton idle"}],
        "files": [file],
    }


def _serving(seen: list[httpx2.Request]) -> httpx2.MockTransport:
    def answer(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        path = request.url.path
        if path.endswith("/models"):
            return httpx2.Response(200, json=_listing())
        names = request.url.params.get_list("name")
        return httpx2.Response(200, json=_lookup(path, names))

    return httpx2.MockTransport(answer)


async def test_models_hold_gear_and_named_bosses(
    anon_client: AsyncClient,
    mock_valkey: AsyncMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[httpx2.Request] = []
    monkeypatch.setattr(client, "_transport", _serving(seen))

    resp = await anon_client.get("/reference/leaderboard-models")

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["gear"]["sapphire"].startswith(
        "https://osrsclans.cc/api/v1/osrs/outfits/0.glb?item="
    )
    assert body["gear"]["sapphire"].endswith("&animation=808")
    tekton = f"{NPCS}/7540/animations/7473.glb"
    assert body["bosses"]["Chambers of Xeric"] == tekton
    assert body["bosses"]["Yama"] is None

    [stored] = [c for c in mock_valkey.set.await_args_list if c.args[0] == CACHE_KEY]
    mock_valkey.get = AsyncMock(return_value=stored.args[1])
    asked = len(seen)
    again = await anon_client.get("/reference/leaderboard-models")
    assert again.json() == body
    assert len(seen) == asked


async def test_models_answer_502_without_osrsclans(
    anon_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    down = httpx2.MockTransport(lambda _: httpx2.Response(500))
    monkeypatch.setattr(client, "_transport", down)

    resp = await anon_client.get("/reference/leaderboard-models")

    assert resp.status_code == 502

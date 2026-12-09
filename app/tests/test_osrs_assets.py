"""The asset manager's OSRSClans routes and the shapes they map answers to."""

from __future__ import annotations

from typing import Any

import httpx2
import pytest
from httpx2 import AsyncClient

from app.services.osrsclans import client as osrsclans_client
from app.tests._osrsclans_shapes import (
    item,
    page,
    sprite,
    sprite_category,
    sprite_frame,
)

_OSRS = "https://api.test/reference/osrs/images"
_COINS = item()
_SPRITE = sprite(frames=[sprite_frame(0, 25), sprite_frame(1, 0, empty=True)])


def _answer(monkeypatch: pytest.MonkeyPatch, routes: dict[str, Any]) -> None:
    def answer(request: httpx2.Request) -> httpx2.Response:
        body = routes.get(request.url.path.removeprefix("/api/v1"))
        return (
            httpx2.Response(404, json={})
            if body is None
            else httpx2.Response(200, json=body)
        )

    monkeypatch.setattr(osrsclans_client, "_transport", httpx2.MockTransport(answer))


async def test_item_list_skips_forms_without_a_name(
    anon_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    pile = item(id=996, name=None, placeholderId=None, stackForms=[])
    _answer(monkeypatch, {"/osrs/items": page([_COINS, pile])})

    body = (await anon_client.get("/reference/osrs/items")).json()

    assert [(i["item_id"], i["icon_url"], i["variant_count"]) for i in body] == [
        (995, f"{_OSRS}/items/995.webp", 3)
    ]


async def test_variants_name_each_form_after_the_item(
    anon_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answer(monkeypatch, {"/osrs/items/995": _COINS})

    body = (await anon_client.get("/reference/osrs/items/995/variants")).json()

    assert [(i["item_id"], i["name"]) for i in body] == [
        (995, "Coins"),
        (14440, "Coins (placeholder)"),
        (996, "Coins x2"),
    ]


async def test_unknown_item_answers_404(
    anon_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answer(monkeypatch, {})
    assert (await anon_client.get("/reference/osrs/items/9999999")).status_code == 404


async def test_sprite_frames_skip_empty_frames(
    anon_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _answer(monkeypatch, {"/osrs/sprites": page([_SPRITE])})

    body = (
        await anon_client.get("/reference/osrs/sprite-frames?category=Staticons")
    ).json()

    frames = [(f["sprite_id"], f["frame_index"], f["webp_url"]) for f in body["items"]]
    assert frames == [(197, 0, f"{_OSRS}/sprites/197.webp?frame=0")]
    assert body["sprites"] == 1


async def test_sprite_categories_drop_the_uncategorised(
    anon_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    categories = [sprite_category(category=None, sprites=1150), sprite_category()]
    _answer(monkeypatch, {"/osrs/sprites/categories": categories})

    body = (await anon_client.get("/reference/osrs/sprites/categories")).json()

    assert body == [{"category": "Staticons", "count": 18}]

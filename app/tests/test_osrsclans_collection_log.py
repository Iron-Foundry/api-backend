"""The `/reference/loot-rates/collection-log` route over the OSRSClans flag."""

from __future__ import annotations

from typing import Any

import httpx2
import pytest
from httpx2 import AsyncClient

from app.services.osrsclans import client
from app.services.osrsclans.collection_log import matching_pages
from app.services.osrsclans.loot_rate_models import LootSource
from app.tests._loot_rate_shapes import loot_rate, loot_source

_COX = "Chambers of Xeric"


def _source(key: str, page: str | None) -> dict[str, Any]:
    return loot_source(source=key, page=key.split("#")[0], collectionLogPage=page)


def _row(item: str, source: str, page: str) -> dict[str, Any]:
    wiki_page = source.split("#")[0]
    return loot_rate(
        itemName=item, source=source, page=wiki_page, collectionLogPage=page
    )


_SOURCE_PAGES = {
    "0": [_source("Ancient chest#Normal Mode", _COX), _source("Kraken", "Kraken")],
    "500": [_source("Ancient chest#Challenge Mode", _COX)],
}


def _answer(request: httpx2.Request, seen: list[str]) -> httpx2.Response:
    params = request.url.params
    if request.url.path.endswith("/sources"):
        items = _SOURCE_PAGES[params["offset"]]
        return httpx2.Response(
            200, json={"items": items, "total": 501, "limit": 500, "offset": 0}
        )
    source = params["source"]
    seen.append(source)
    rows = [_row("Twisted bow", source, _COX), _row("Tormented synapse", source, "X")]
    return httpx2.Response(
        200, json={"items": rows, "total": 2, "limit": 100, "offset": 0}
    )


async def test_collection_log_gathers_every_source_of_page(
    anon_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []
    transport = httpx2.MockTransport(lambda request: _answer(request, seen))
    monkeypatch.setattr(client, "_transport", transport)

    resp = await anon_client.get(
        "/reference/loot-rates/collection-log?name=CHAMBERS OF XERIC"
    )

    assert resp.status_code == 200, resp.text
    assert sorted(seen) == ["Ancient chest#Challenge Mode", "Ancient chest#Normal Mode"]
    rows = resp.json()["items"]
    assert {(r["item_name"], r["collection_log_page"]) for r in rows} == {
        ("Twisted bow", _COX)
    }
    assert len(rows) == 2


def _named_sources(*pages: str | None) -> list[LootSource]:
    return [
        LootSource.model_validate(_source(f"Source {i}", page))
        for i, page in enumerate(pages)
    ]


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("kril", ["K'ril Tsutsaroth"]),
        ("Vetion", ["Vet'ion and Calvar'ion"]),
        ("K" + chr(0x2019) + "RIL tsutsaroth", ["K'ril Tsutsaroth"]),
        ("kraken", ["Kraken", "Kraken boss", "Cave kraken"]),
    ],
)
def test_pages_match_without_case_or_apostrophes(q: str, expected: list[str]) -> None:
    sources = _named_sources(
        "K'ril Tsutsaroth",
        "Vet'ion and Calvar'ion",
        "Vet'ion and Calvar'ion",
        "Cave kraken",
        "Kraken boss",
        "Kraken",
        "Chambers of Xeric",
        None,
    )
    assert [p.name for p in matching_pages(sources, q, 20)] == expected


def test_page_counts_its_sources() -> None:
    sources = _named_sources("Vet'ion and Calvar'ion", "Vet'ion and Calvar'ion")
    assert matching_pages(sources, "calvar", 20)[0].sources == 2

"""The drops of a player card: the rarest distinct items, with their image, rate and price."""

from __future__ import annotations

from typing import Any

from app.routers.frenzy._player_drops import DROPS_PER_PLAYER, player_drops
from app.services.frenzy_player_cards.prices import price_map, rate_sources
from app.services.osrsclans.loot_rate_models import LootRate
from app.tests._loot_rate_shapes import loot_rate

SOURCE = "Vorkath#Post-quest"


def _item(
    name: str, denom: int | None, icon: str | None = "img", rate: str | None = SOURCE
) -> dict[str, Any]:
    return {
        "name": name,
        "drop_denom": denom,
        "icon_url": icon and f"{icon}/{name}",
        "rate_source": rate,
    }


def _tiers(*items: dict[str, Any]) -> dict[str, Any]:
    return {"Tier 1": {"sources": [{"name": "Vorkath", "items": list(items)}]}}


def test_rarest_first_with_price_and_image() -> None:
    tiers = _tiers(_item("Head", 50), _item("Visage", 5000), _item("Jar", 3000))
    keys = {("Tier 1", "Vorkath", n) for n in ("Head", "Visage", "Jar")}
    drops = player_drops(tiers, keys, {SOURCE: {"Visage": 2_000_000}})
    assert drops == [
        {"icon_url": "img/Visage", "drop_denom": 5000, "price": 2_000_000},
        {"icon_url": "img/Jar", "drop_denom": 3000, "price": None},
        {"icon_url": "img/Head", "drop_denom": 50, "price": None},
    ]


def test_drops_without_image_or_card_left_out() -> None:
    tiers = _tiers(_item("Head", 50, icon=None), _item("Jar", 3000))
    keys = {
        ("Tier 1", "Vorkath", "Head"),
        ("Tier 1", "Vorkath", "Jar"),
        ("Tier 2", "Zulrah", "Jar"),
    }
    assert [d["icon_url"] for d in player_drops(tiers, keys, {})] == ["img/Jar"]


def test_at_most_twelve_drops() -> None:
    items = [_item(f"Item {n}", 100 + n) for n in range(20)]
    keys = {("Tier 1", "Vorkath", i["name"]) for i in items}
    drops = player_drops(_tiers(*items), keys, {})
    assert len(drops) == DROPS_PER_PLAYER
    assert drops[0]["drop_denom"] == 119


def test_prices_skip_unpriced_rows() -> None:
    rows = [
        LootRate.model_validate(loot_rate(itemName=n, gePrice=p))
        for n, p in (("Head", None), ("Visage", 9))
    ]
    tiers = _tiers(_item("Head", 50), _item("Jar", 3000, rate=None))
    assert price_map(rows) == {"Visage": 9}
    assert rate_sources(tiers) == {SOURCE}

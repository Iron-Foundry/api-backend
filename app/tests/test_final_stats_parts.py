from __future__ import annotations

from app.services.final_stats.parts import combat_achievements, rarest_items
from app.services.final_stats.rarity import one_in
from app.services.osrsclans.loot_rate_models import LootRate
from app.tests._loot_rate_shapes import loot_rate


def test_rarity_takes_the_best_chance() -> None:
    rates = [
        LootRate.model_validate(loot_rate(itemId=1, chance=1 / 5000)),
        LootRate.model_validate(loot_rate(itemId=1, chance=1 / 128)),
        LootRate.model_validate(loot_rate(itemId=2, chance=None, chancePerRaid=0.01)),
    ]
    assert one_in(rates) == {1: 128, 2: 100}


def test_rarest_items_show_each_item_once() -> None:
    items = [
        {"itemId": 1, "name": "Common"},
        {"itemId": 2, "name": "Rare"},
        {"itemId": 2, "name": "Rare"},
        {"itemId": 3, "name": "Shown"},
    ]
    rarest = rarest_items(items, {1: 10, 2: 500, 3: 900}, {"shown"})
    assert [item.name for item in rarest] == ["Rare", "Common"]


def test_no_catalog_means_no_achievements() -> None:
    assert combat_achievements([], {1}) is None

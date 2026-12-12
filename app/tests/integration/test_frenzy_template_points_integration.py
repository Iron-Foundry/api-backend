"""A saved frenzy template stores the points the server sets, and its Points/EHB."""

from __future__ import annotations

import pytest
from httpx2 import AsyncClient

pytestmark = pytest.mark.integration


def _tiers(points: int) -> dict[str, object]:
    item = {"name": "Scurry", "drop_denom": 3000, "kph": 60, "points": points}
    return {
        "Easy": {
            "budget_pct": 100,
            "sources": [{"name": "Scurrius", "items": [item]}],
        }
    }


async def test_saved_template_gets_capped_points(staff_client: AsyncClient) -> None:
    created = await staff_client.post(
        "/frenzy/templates", json={"name": "Cap", "tiers": _tiers(7)}
    )
    path = f"/frenzy/templates/{created.json()['id']}"
    await staff_client.put(path, json={"name": "Cap", "tiers": _tiers(9)})

    tier = (await staff_client.get(path)).json()["tiers"]["Easy"]
    assert tier["sources"][0]["items"][0]["points"] == 666667
    assert "budget_pct" not in tier


@pytest.mark.parametrize(("value", "status"), [(12.5, 200), (0, 422)])
async def test_template_keeps_points_per_ehb(
    staff_client: AsyncClient, value: float, status: int
) -> None:
    created = await staff_client.post("/frenzy/templates", json={"name": "Rate"})
    path = f"/frenzy/templates/{created.json()['id']}"

    resp = await staff_client.put(path, json={"name": "Rate", "points_per_ehb": value})

    assert resp.status_code == status, resp.text
    stored = (await staff_client.get(path)).json()["points_per_ehb"]
    assert stored == (value if status == 200 else None)

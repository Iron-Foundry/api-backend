"""A frenzy template keeps one rail icon for each fixed board section."""

from __future__ import annotations

import pytest
from httpx2 import AsyncClient

pytestmark = pytest.mark.integration

SPRITE = "https://osrsclans.cc/api/v1/osrs/sprites/{}.webp"


async def test_revert_restores_the_section_icons(staff_client: AsyncClient) -> None:
    first = {"Activities": SPRITE.format(1), "Charts": SPRITE.format(2)}
    created = await staff_client.post(
        "/frenzy/templates", json={"name": "Icons", "section_icons": first}
    )
    path = f"/frenzy/templates/{created.json()['id']}"
    later = {"Milestones": SPRITE.format(3)}
    await staff_client.put(path, json={"name": "Icons", "section_icons": later})
    assert (await staff_client.get(path)).json()["section_icons"] == later

    versions = (await staff_client.get(f"{path}/versions")).json()
    oldest = min(versions, key=lambda v: v["version_number"])
    await staff_client.post(f"{path}/revert/{oldest['id']}")

    assert (await staff_client.get(path)).json()["section_icons"] == first


@pytest.mark.parametrize(
    ("section", "status"),
    [("Multipliers", 201), ("Priorities", 422), ("Easy", 422)],
    ids=["fixed-section", "plan-section", "tier"],
)
async def test_only_fixed_sections_take_an_icon(
    staff_client: AsyncClient, section: str, status: int
) -> None:
    resp = await staff_client.post(
        "/frenzy/templates",
        json={"name": "Icons", "section_icons": {section: SPRITE.format(4)}},
    )
    assert resp.status_code == status, resp.text

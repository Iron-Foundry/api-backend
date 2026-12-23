"""Real-DB lifecycle for the surveys router: staff create -> open -> persistence."""

from __future__ import annotations

import pytest
import sqlalchemy as sa
from httpx2 import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine

pytestmark = pytest.mark.integration


async def test_survey_create_and_open(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    payload = {
        "title": "Applicant Screening",
        "category": "application",
        "fields": [{"id": "q1", "type": "text", "label": "Your RSN", "required": True}],
    }
    created = await staff_client.post("/surveys/", json=payload)
    assert created.status_code == 201, created.text
    template_id = created.json()["template_id"]
    assert created.json()["is_open"] is False

    async with seed_engine.connect() as conn:
        row = (
            await conn.execute(
                sa.text(
                    "SELECT title, questions FROM survey_templates "
                    "WHERE template_id = :tid"
                ),
                {"tid": template_id},
            )
        ).one()
    assert row.title == "Applicant Screening"
    assert row.questions["fields"][0]["label"] == "Your RSN"

    opened = await staff_client.patch(
        f"/surveys/{template_id}/open", json={"is_open": True}
    )
    assert opened.status_code == 200
    assert opened.json()["is_open"] is True

    async with seed_engine.connect() as conn:
        questions = (
            await conn.execute(
                sa.text(
                    "SELECT questions FROM survey_templates WHERE template_id = :tid"
                ),
                {"tid": template_id},
            )
        ).scalar_one()
    assert questions["is_open"] is True


async def test_create_survey_non_staff_forbidden(client: AsyncClient) -> None:
    resp = await client.post("/surveys/", json={"title": "x", "fields": []})
    assert resp.status_code == 403


async def _template(staff_client: AsyncClient) -> str:
    created = await staff_client.post(
        "/surveys/", json={"title": "Spare", "fields": []}
    )
    assert created.status_code == 201, created.text
    return str(created.json()["template_id"])


async def _kept(seed_engine: AsyncEngine, template_id: str) -> bool:
    async with seed_engine.connect() as conn:
        found = await conn.execute(
            sa.text("SELECT 1 FROM survey_templates WHERE template_id = :tid"),
            {"tid": template_id},
        )
        return found.first() is not None


async def test_unanswered_template_deletes(
    staff_client: AsyncClient, seed_engine: AsyncEngine
) -> None:
    template_id = await _template(staff_client)

    resp = await staff_client.delete(f"/surveys/{template_id}")

    assert resp.status_code == 204, resp.text
    assert not await _kept(seed_engine, template_id)
    assert (await staff_client.delete(f"/surveys/{template_id}")).status_code == 404


@pytest.mark.parametrize(
    "use",
    [
        "INSERT INTO web_survey_submissions (template_id, discord_user_id, answers) "
        "VALUES (:tid, 900001, '{}')",
        # A Discord answer belongs to a ticket: survey_responses.ticket_id -> tickets.
        "WITH t AS (INSERT INTO tickets (guild_id, ticket_type, created_at, creator_id, "
        "creator_name) VALUES (1, 'survey', now(), 900001, 'Iron Ada') RETURNING ticket_id) "
        "INSERT INTO survey_responses (ticket_id, template_id, responses) "
        "SELECT ticket_id, :tid, '{}' FROM t",
        "INSERT INTO survey_active (id, template_id) VALUES (1, :tid)",
    ],
)
async def test_used_template_is_kept(
    staff_client: AsyncClient, seed_engine: AsyncEngine, use: str
) -> None:
    template_id = await _template(staff_client)
    async with seed_engine.begin() as conn:
        await conn.execute(sa.text(use), {"tid": template_id})

    resp = await staff_client.delete(f"/surveys/{template_id}")

    assert resp.status_code == 409, resp.text
    assert await _kept(seed_engine, template_id)


async def test_delete_survey_non_staff_forbidden(client: AsyncClient) -> None:
    assert (await client.delete("/surveys/anything")).status_code == 403

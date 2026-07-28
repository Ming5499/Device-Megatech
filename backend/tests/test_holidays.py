import uuid
from datetime import date

import pytest
from sqlalchemy import text

from app.core.security import hash_password
from app.services.holiday_service import is_holiday


async def _login_as(client, db_session, email, role="HR"):
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'Test', :email, :hash, :role, false, true)"
        ),
        {"id": emp_id, "email": email, "hash": hash_password("Secret@123"), "role": role},
    )
    await db_session.commit()
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return resp.json()["data"]["access_token"], emp_id


@pytest.mark.asyncio
async def test_hr_creates_multi_day_holiday(client, db_session):
    token, _ = await _login_as(client, db_session, "hr1@company.com", role="HR")

    response = await client.post(
        "/api/holidays",
        json={"name": "Tết Nguyên Đán", "date_from": "2026-02-16", "date_to": "2026-02-20"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["date_from"] == "2026-02-16"
    assert body["date_to"] == "2026-02-20"


@pytest.mark.asyncio
async def test_create_holiday_rejects_end_before_start(client, db_session):
    token, _ = await _login_as(client, db_session, "hr2@company.com", role="HR")

    response = await client.post(
        "/api/holidays",
        json={"name": "Bad", "date_from": "2026-02-20", "date_to": "2026-02-16"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_DATE_RANGE"


@pytest.mark.asyncio
async def test_soft_delete_hides_holiday_from_list(client, db_session):
    token, _ = await _login_as(client, db_session, "hr3@company.com", role="HR")
    create_resp = await client.post(
        "/api/holidays",
        json={"name": "Quốc khánh", "date_from": "2026-09-02", "date_to": "2026-09-02"},
        headers={"Authorization": f"Bearer {token}"},
    )
    holiday_id = create_resp.json()["data"]["id"]

    await client.patch(
        f"/api/holidays/{holiday_id}",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {token}"},
    )

    list_resp = await client.get("/api/holidays", headers={"Authorization": f"Bearer {token}"})
    assert not any(h["id"] == holiday_id for h in list_resp.json()["data"])


@pytest.mark.asyncio
async def test_is_holiday_true_within_range(db_session):
    await db_session.execute(
        text("INSERT INTO holidays (name, date_from, date_to) VALUES ('Tết', '2026-02-16', '2026-02-20')")
    )
    await db_session.commit()

    assert await is_holiday(db_session, date(2026, 2, 18)) is True
    assert await is_holiday(db_session, date(2026, 2, 21)) is False

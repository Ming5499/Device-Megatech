import uuid

import pytest
from sqlalchemy import text

from app.core.security import hash_password


async def _login_as(client, db_session, email, role="HR"):
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'Test', :email, :hash, :role, true, true)"
        ),
        {"id": emp_id, "email": email, "hash": hash_password("Secret@123"), "role": role},
    )
    await db_session.commit()
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return resp.json()["data"]["access_token"], emp_id


@pytest.mark.asyncio
async def test_hr_creates_location_auto_approved(client, db_session):
    token, _ = await _login_as(client, db_session, "hr1@company.com", role="HR")

    response = await client.post(
        "/api/checkin-locations",
        json={"name": "Chi nhánh Đà Nẵng", "address": "123 Lê Duẩn", "latitude": 16.06, "longitude": 108.22},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["approval_status"] == "approved"
    assert body["name"] == "Chi nhánh Đà Nẵng"


@pytest.mark.asyncio
async def test_employee_registers_location_stays_pending(client, db_session):
    token, _ = await _login_as(client, db_session, "emp1@company.com", role="EMPLOYEE")

    response = await client.post(
        "/api/attendance/register-location",
        json={"name": "Khách hàng ABC", "latitude": 16.06, "longitude": 108.22},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["approval_status"] == "pending"


@pytest.mark.asyncio
async def test_register_location_rejects_when_allow_remote_false(client, db_session):
    emp_id = str(uuid.uuid4())
    email = "noremote@company.com"
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'No Remote', :email, :hash, 'EMPLOYEE', false, true)"
        ),
        {"id": emp_id, "email": email, "hash": hash_password("Secret@123")},
    )
    await db_session.commit()
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    token = resp.json()["data"]["access_token"]

    response = await client.post(
        "/api/attendance/register-location",
        json={"name": "X", "latitude": 16.0, "longitude": 108.0},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "REMOTE_NOT_ALLOWED"


@pytest.mark.asyncio
async def test_employee_cannot_create_via_hr_route(client, db_session):
    token, _ = await _login_as(client, db_session, "emp2@company.com", role="EMPLOYEE")

    response = await client.post(
        "/api/checkin-locations",
        json={"name": "X", "latitude": 16.0, "longitude": 108.0},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_hr_approves_pending_location(client, db_session):
    token, emp_id = await _login_as(client, db_session, "hr2@company.com", role="HR")
    reg = await client.post(
        "/api/attendance/register-location",
        json={"name": "Site X", "latitude": 16.0, "longitude": 108.0},
        headers={"Authorization": f"Bearer {token}"},
    )
    location_id = reg.json()["data"]["id"]

    response = await client.patch(
        f"/api/checkin-locations/{location_id}",
        json={"approval_status": "approved"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["approval_status"] == "approved"


@pytest.mark.asyncio
async def test_list_locations_filters_by_approval_status(client, db_session):
    token, _ = await _login_as(client, db_session, "hr3@company.com", role="HR")
    await client.post(
        "/api/checkin-locations",
        json={"name": "Approved One", "latitude": 16.0, "longitude": 108.0},
        headers={"Authorization": f"Bearer {token}"},
    )

    response = await client.get(
        "/api/checkin-locations?approval_status=approved",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert all(r["approval_status"] == "approved" for r in response.json()["data"])

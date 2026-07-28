import uuid

import pytest
from sqlalchemy import text

from app.core.security import hash_password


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
async def test_hr_creates_leave_type(client, db_session):
    token, _ = await _login_as(client, db_session, "hr1@company.com", role="HR")

    response = await client.post(
        "/api/leave-types",
        json={"name": "Nghỉ phép năm", "color": "#2E6FF2", "requires_allocation": True},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["name"] == "Nghỉ phép năm"
    assert body["requires_allocation"] is True
    assert body["is_active"] is True


@pytest.mark.asyncio
async def test_employee_cannot_create_leave_type(client, db_session):
    token, _ = await _login_as(client, db_session, "emp1@company.com", role="EMPLOYEE")

    response = await client.post(
        "/api/leave-types",
        json={"name": "X", "color": "#000000"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_employee_can_list_leave_types(client, db_session):
    hr_token, _ = await _login_as(client, db_session, "hr2@company.com", role="HR")
    await client.post(
        "/api/leave-types",
        json={"name": "Nghỉ ốm", "color": "#DC2626", "requires_allocation": False},
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    emp_token, _ = await _login_as(client, db_session, "emp2@company.com", role="EMPLOYEE")

    response = await client.get("/api/leave-types", headers={"Authorization": f"Bearer {emp_token}"})

    assert response.status_code == 200
    assert any(t["name"] == "Nghỉ ốm" for t in response.json()["data"])


@pytest.mark.asyncio
async def test_update_leave_type_soft_deletes(client, db_session):
    token, _ = await _login_as(client, db_session, "hr3@company.com", role="HR")
    create_resp = await client.post(
        "/api/leave-types",
        json={"name": "Nghỉ tạm", "color": "#000000"},
        headers={"Authorization": f"Bearer {token}"},
    )
    type_id = create_resp.json()["data"]["id"]

    response = await client.patch(
        f"/api/leave-types/{type_id}",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["is_active"] is False

    list_resp = await client.get("/api/leave-types", headers={"Authorization": f"Bearer {token}"})
    assert not any(t["id"] == type_id for t in list_resp.json()["data"])

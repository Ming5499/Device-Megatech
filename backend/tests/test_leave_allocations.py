import uuid
from datetime import date

import pytest
from sqlalchemy import text

from app.core.security import hash_password
from app.services.leave_allocation_service import get_leave_balance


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


async def _insert_employee(db_session, full_name="Emp"):
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, :name, :email, 'x', 'EMPLOYEE', false, true)"
        ),
        {"id": emp_id, "name": full_name, "email": f"{uuid.uuid4().hex[:8]}@company.com"},
    )
    await db_session.commit()
    return emp_id


async def _insert_leave_type(db_session, requires_allocation=True):
    type_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO leave_types (id, name, color, requires_allocation) "
            "VALUES (:id, 'Nghỉ phép năm', '#2E6FF2', :req)"
        ),
        {"id": type_id, "req": requires_allocation},
    )
    await db_session.commit()
    return type_id


@pytest.mark.asyncio
async def test_hr_grants_allocation_to_multiple_employees(client, db_session):
    token, _ = await _login_as(client, db_session, "hr1@company.com", role="HR")
    emp1 = await _insert_employee(db_session, "NV Một")
    emp2 = await _insert_employee(db_session, "NV Hai")
    type_id = await _insert_leave_type(db_session)

    response = await client.post(
        "/api/leave-allocations",
        json={
            "employee_ids": [emp1, emp2], "leave_type_id": type_id,
            "days_granted": 12, "valid_from": "2026-01-01", "valid_to": "2026-12-31",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert len(response.json()["data"]) == 2


@pytest.mark.asyncio
async def test_get_leave_balance_computed_correctly(db_session):
    emp_id = await _insert_employee(db_session)
    type_id = await _insert_leave_type(db_session)
    await db_session.execute(
        text(
            "INSERT INTO leave_allocations (employee_id, leave_type_id, days_granted, valid_from, valid_to) "
            "VALUES (:emp, :type, 12, '2026-01-01', '2026-12-31')"
        ),
        {"emp": emp_id, "type": type_id},
    )
    await db_session.execute(
        text(
            "INSERT INTO leave_requests (employee_id, leave_type_id, date_from, date_to, days_count, status, created_by) "
            "VALUES (:emp, :type, '2026-03-01', '2026-03-02', 2, 'approved', :emp)"
        ),
        {"emp": emp_id, "type": type_id},
    )
    await db_session.commit()

    balance = await get_leave_balance(db_session, emp_id, type_id, date(2026, 6, 1))

    assert balance == 10


@pytest.mark.asyncio
async def test_list_balance_summary_includes_employee_and_type(client, db_session):
    token, _ = await _login_as(client, db_session, "hr2@company.com", role="HR")
    emp_id = await _insert_employee(db_session, "NV Ba")
    type_id = await _insert_leave_type(db_session)
    await client.post(
        "/api/leave-allocations",
        json={"employee_ids": [emp_id], "leave_type_id": type_id, "days_granted": 12, "valid_from": "2026-01-01", "valid_to": "2026-12-31"},
        headers={"Authorization": f"Bearer {token}"},
    )

    response = await client.get("/api/leave-allocations", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    row = next(r for r in response.json()["data"] if r["employee"]["id"] == emp_id)
    assert row["days_granted"] == 12
    assert row["days_used"] == 0
    assert row["days_remaining"] == 12


@pytest.mark.asyncio
async def test_employee_cannot_create_allocation(client, db_session):
    token, _ = await _login_as(client, db_session, "emp1@company.com", role="EMPLOYEE")

    response = await client.post(
        "/api/leave-allocations",
        json={"employee_ids": [], "leave_type_id": str(uuid.uuid4()), "days_granted": 1, "valid_from": "2026-01-01", "valid_to": "2026-12-31"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_allocation_with_zero_days_granted_returns_400(client, db_session):
    token, _ = await _login_as(client, db_session, "hr3@company.com", role="HR")
    emp_id = await _insert_employee(db_session, "NV Zero")
    type_id = await _insert_leave_type(db_session)

    response = await client.post(
        "/api/leave-allocations",
        json={
            "employee_ids": [emp_id], "leave_type_id": type_id,
            "days_granted": 0, "valid_from": "2026-01-01", "valid_to": "2026-12-31",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_DAYS_GRANTED"


@pytest.mark.asyncio
async def test_allocation_with_negative_days_granted_returns_400(client, db_session):
    token, _ = await _login_as(client, db_session, "hr4@company.com", role="HR")
    emp_id = await _insert_employee(db_session, "NV Negative")
    type_id = await _insert_leave_type(db_session)

    response = await client.post(
        "/api/leave-allocations",
        json={
            "employee_ids": [emp_id], "leave_type_id": type_id,
            "days_granted": -5, "valid_from": "2026-01-01", "valid_to": "2026-12-31",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_DAYS_GRANTED"


@pytest.mark.asyncio
async def test_allocation_with_nonexistent_employee_returns_404(client, db_session):
    token, _ = await _login_as(client, db_session, "hr5@company.com", role="HR")
    nonexistent_emp_id = str(uuid.uuid4())
    type_id = await _insert_leave_type(db_session)

    response = await client.post(
        "/api/leave-allocations",
        json={
            "employee_ids": [nonexistent_emp_id], "leave_type_id": type_id,
            "days_granted": 12, "valid_from": "2026-01-01", "valid_to": "2026-12-31",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_export_leave_balance_returns_xlsx(client, db_session):
    token, _ = await _login_as(client, db_session, "hr3@company.com", role="HR")
    emp_id = await _insert_employee(db_session, "NV Export")
    type_id = await _insert_leave_type(db_session)
    await client.post(
        "/api/leave-allocations",
        json={"employee_ids": [emp_id], "leave_type_id": type_id, "days_granted": 12, "valid_from": "2026-01-01", "valid_to": "2026-12-31"},
        headers={"Authorization": f"Bearer {token}"},
    )

    response = await client.get("/api/leave-allocations/export", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

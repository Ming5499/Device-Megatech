import uuid
from datetime import date

import pytest
from sqlalchemy import text

from app.core.security import hash_password
from app.services.leave_request_service import calculate_days_count


async def _login_as(client, db_session, email, role="EMPLOYEE"):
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


async def _insert_leave_type(db_session, requires_allocation=True, name="Nghỉ phép năm"):
    type_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO leave_types (id, name, color, requires_allocation) VALUES (:id, :name, '#2E6FF2', :req)"),
        {"id": type_id, "name": name, "req": requires_allocation},
    )
    await db_session.commit()
    return type_id


async def _grant_allocation(db_session, emp_id, type_id, days=12):
    await db_session.execute(
        text(
            "INSERT INTO leave_allocations (employee_id, leave_type_id, days_granted, valid_from, valid_to) "
            "VALUES (:emp, :type, :days, '2026-01-01', '2026-12-31')"
        ),
        {"emp": emp_id, "type": type_id, "days": days},
    )
    await db_session.commit()


def test_calculate_days_count_full_day_range():
    assert calculate_days_count(date(2026, 3, 1), date(2026, 3, 3), None) == 3


def test_calculate_days_count_half_day():
    assert calculate_days_count(date(2026, 3, 1), date(2026, 3, 1), "morning") == 0.5


@pytest.mark.asyncio
async def test_employee_submits_own_request(client, db_session):
    token, emp_id = await _login_as(client, db_session, "emp1@company.com")
    type_id = await _insert_leave_type(db_session, requires_allocation=False)

    response = await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-04-15", "date_to": "2026-04-15", "reason": "Ốm"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "pending"


@pytest.mark.asyncio
async def test_employee_cannot_submit_for_someone_else(client, db_session):
    token, emp_id = await _login_as(client, db_session, "emp2@company.com")
    other_token, other_id = await _login_as(client, db_session, "emp3@company.com")
    type_id = await _insert_leave_type(db_session, requires_allocation=False)

    response = await client.post(
        "/api/leave-requests",
        json={"employee_id": other_id, "leave_type_id": type_id, "date_from": "2026-04-15", "date_to": "2026-04-15"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    list_resp = await client.get("/api/leave-requests", headers={"Authorization": f"Bearer {token}"})
    assert list_resp.json()["data"][0]["employee"]["id"] == emp_id  # forced to self, not other_id


@pytest.mark.asyncio
async def test_hr_submits_on_behalf_of_employee(client, db_session):
    hr_token, _ = await _login_as(client, db_session, "hr1@company.com", role="HR")
    _, emp_id = await _login_as(client, db_session, "emp4@company.com")
    type_id = await _insert_leave_type(db_session, requires_allocation=False)

    response = await client.post(
        "/api/leave-requests",
        json={"employee_id": emp_id, "leave_type_id": type_id, "date_from": "2026-04-15", "date_to": "2026-04-15"},
        headers={"Authorization": f"Bearer {hr_token}"},
    )

    assert response.status_code == 200
    list_resp = await client.get(
        f"/api/leave-requests?emp_id={emp_id}", headers={"Authorization": f"Bearer {hr_token}"}
    )
    assert list_resp.json()["data"][0]["employee"]["id"] == emp_id


@pytest.mark.asyncio
async def test_hr_submits_on_behalf_of_nonexistent_employee_returns_404(client, db_session):
    hr_token, _ = await _login_as(client, db_session, "hr1c@company.com", role="HR")
    type_id = await _insert_leave_type(db_session, requires_allocation=False)
    bogus_emp_id = str(uuid.uuid4())

    response = await client.post(
        "/api/leave-requests",
        json={"employee_id": bogus_emp_id, "leave_type_id": type_id, "date_from": "2026-04-15", "date_to": "2026-04-15"},
        headers={"Authorization": f"Bearer {hr_token}"},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_rejects_overlapping_request(client, db_session):
    token, _ = await _login_as(client, db_session, "emp5@company.com")
    type_id = await _insert_leave_type(db_session, requires_allocation=False)
    headers = {"Authorization": f"Bearer {token}"}
    await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-05-01", "date_to": "2026-05-05"},
        headers=headers,
    )

    response = await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-05-03", "date_to": "2026-05-03"},
        headers=headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "OVERLAPPING_REQUEST"


@pytest.mark.asyncio
async def test_rejects_when_balance_insufficient(client, db_session):
    token, emp_id = await _login_as(client, db_session, "emp6@company.com")
    type_id = await _insert_leave_type(db_session, requires_allocation=True)
    await _grant_allocation(db_session, emp_id, type_id, days=1)

    response = await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-06-01", "date_to": "2026-06-03"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INSUFFICIENT_BALANCE"


@pytest.mark.asyncio
async def test_allows_morning_and_afternoon_half_day_on_same_date(client, db_session):
    token, _ = await _login_as(client, db_session, "emp5b@company.com")
    type_id = await _insert_leave_type(db_session, requires_allocation=False)
    headers = {"Authorization": f"Bearer {token}"}
    await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-05-10", "date_to": "2026-05-10", "half_day": "morning"},
        headers=headers,
    )

    response = await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-05-10", "date_to": "2026-05-10", "half_day": "afternoon"},
        headers=headers,
    )

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_rejects_same_buoi_half_day_twice(client, db_session):
    token, _ = await _login_as(client, db_session, "emp5c@company.com")
    type_id = await _insert_leave_type(db_session, requires_allocation=False)
    headers = {"Authorization": f"Bearer {token}"}
    await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-05-11", "date_to": "2026-05-11", "half_day": "morning"},
        headers=headers,
    )

    response = await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-05-11", "date_to": "2026-05-11", "half_day": "morning"},
        headers=headers,
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_allows_when_type_does_not_require_allocation(client, db_session):
    token, _ = await _login_as(client, db_session, "emp7@company.com")
    type_id = await _insert_leave_type(db_session, requires_allocation=False, name="Nghỉ không lương")

    response = await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-06-10", "date_to": "2026-06-20"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_hr_reviews_pending_request(client, db_session):
    token, emp_id = await _login_as(client, db_session, "emp8@company.com")
    type_id = await _insert_leave_type(db_session, requires_allocation=False)
    create_resp = await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-07-01", "date_to": "2026-07-01"},
        headers={"Authorization": f"Bearer {token}"},
    )
    request_id = create_resp.json()["data"]["id"]
    hr_token, _ = await _login_as(client, db_session, "hr2@company.com", role="HR")

    response = await client.patch(
        f"/api/leave-requests/{request_id}/review",
        json={"status": "approved"},
        headers={"Authorization": f"Bearer {hr_token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "approved"


@pytest.mark.asyncio
async def test_hr_rejects_pending_request(client, db_session):
    token, emp_id = await _login_as(client, db_session, "emp8b@company.com")
    type_id = await _insert_leave_type(db_session, requires_allocation=False)
    create_resp = await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-07-02", "date_to": "2026-07-02"},
        headers={"Authorization": f"Bearer {token}"},
    )
    request_id = create_resp.json()["data"]["id"]
    hr_token, _ = await _login_as(client, db_session, "hr2b@company.com", role="HR")

    response = await client.patch(
        f"/api/leave-requests/{request_id}/review",
        json={"status": "rejected"},
        headers={"Authorization": f"Bearer {hr_token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "rejected"


@pytest.mark.asyncio
async def test_employee_cannot_review(client, db_session):
    token, _ = await _login_as(client, db_session, "emp9@company.com")

    response = await client.patch(
        f"/api/leave-requests/{uuid.uuid4()}/review",
        json={"status": "approved"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_yearly_overview_expands_multi_day_request(client, db_session):
    from app.services.leave_request_service import get_yearly_overview

    token, emp_id = await _login_as(client, db_session, "emp10@company.com")
    type_id = await _insert_leave_type(db_session, requires_allocation=False)
    await client.post(
        "/api/leave-requests",
        json={"leave_type_id": type_id, "date_from": "2026-07-06", "date_to": "2026-07-08"},
        headers={"Authorization": f"Bearer {token}"},
    )

    days = await get_yearly_overview(db_session, 2026)

    covered = {d["date"] for d in days}
    assert {"2026-07-06", "2026-07-07", "2026-07-08"} <= covered
    assert all(d["status"] == "pending" for d in days if d["date"] in covered)


@pytest.mark.asyncio
async def test_overview_route_requires_hr_role(client, db_session):
    token, _ = await _login_as(client, db_session, "emp11@company.com")

    response = await client.get("/api/leave-requests/overview?year=2026", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403

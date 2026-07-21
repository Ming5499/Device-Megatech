import uuid
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import text

from app.core.security import hash_password


async def _login_as(client, db_session, email, role="DIRECTOR"):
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
async def test_dashboard_summary_counts_todays_attendance(client, db_session):
    token, _ = await _login_as(client, db_session, "director-dash@company.com")

    today = date.today()
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days) "
            "VALUES (:id, 'Ca hanh chinh', '00:00', '23:59', 600, '{1,2,3,4,5,6,7}')"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Nhan Vien Dash', 'empdash@company.com', 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite')"
        ),
        {
            "emp": emp_id,
            "shift": shift_id,
            "date": today,
            "checkin": datetime.now(timezone.utc),
        },
    )
    await db_session.commit()

    response = await client.get("/api/dashboard/summary", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["date"] == today.isoformat()
    assert data["stats"]["on_time"] >= 1
    assert any(c["full_name"] == "Nhan Vien Dash" for c in data["recent_checkins"])


@pytest.mark.asyncio
async def test_dashboard_summary_employee_role_forbidden(client, db_session):
    token, _ = await _login_as(client, db_session, "empdash2@company.com", role="EMPLOYEE")

    response = await client.get("/api/dashboard/summary", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_dashboard_summary_is_cached_for_30_seconds(client, db_session):
    from app.core.redis_client import get_redis
    from app.services import dashboard_service

    baseline = await dashboard_service.get_dashboard_summary(db_session)
    baseline_count = baseline["stats"]["total_employees"]

    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'Cached Out', 'cached-out@company.com', 'x', 'EMPLOYEE', false, true)"
        ),
        {"id": str(uuid.uuid4())},
    )
    await db_session.commit()

    still_cached = await dashboard_service.get_dashboard_summary(db_session)
    assert still_cached["stats"]["total_employees"] == baseline_count

    await get_redis().delete(dashboard_service.CACHE_KEY)
    fresh = await dashboard_service.get_dashboard_summary(db_session)
    assert fresh["stats"]["total_employees"] == baseline_count + 1

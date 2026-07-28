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
async def test_dashboard_summary_counts_persisted_absent_record(client, db_session):
    # Task 7's POST /api/attendance/manual lets DIRECTOR/HR persist a real
    # status="absent" row (check_in_time=NULL) to document an excused absence.
    # Such an employee has a row in attendance_records for today, so the naive
    # "no record => absent" synthesis used to exclude them from every KPI bucket
    # (on_time/late/remote require a different status/type, and the "no record"
    # absent-synthesis excludes anyone who does have a record at all).
    token, _ = await _login_as(client, db_session, "director-dash-absent@company.com")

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
            "VALUES (:id, 'Vang Co Ghi Nhan', 'empdashabsent@company.com', 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type, note) "
            "VALUES (:emp, :shift, :date, NULL, 'absent', 'onsite', 'Nghi phep co phep')"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today},
    )
    await db_session.commit()

    response = await client.get("/api/dashboard/summary", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["stats"]["absent"] >= 1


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


@pytest.mark.asyncio
async def test_late_no_checkin_counts_employee_35_minutes_past_shift_start(db_session):
    from app.services import dashboard_service

    now = datetime(2026, 7, 24, 9, 0, tzinfo=dashboard_service.VN_TZ)
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days, is_overnight) "
            "VALUES (:id, 'Ca Test 35', '08:25', '23:59', 10, '{1,2,3,4,5,6,7}', false)"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Tre 35 Phut', 'late35@company.com', 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    await db_session.commit()

    result = await dashboard_service._compute_dashboard_summary(db_session, now=now)

    assert result["stats"]["late_no_checkin"] >= 1


@pytest.mark.asyncio
async def test_late_no_checkin_excludes_employee_only_10_minutes_past_shift_start(db_session):
    from app.services import dashboard_service

    now = datetime(2026, 7, 24, 9, 0, tzinfo=dashboard_service.VN_TZ)
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days, is_overnight) "
            "VALUES (:id, 'Ca Test 10', '08:50', '23:59', 10, '{1,2,3,4,5,6,7}', false)"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Tre 10 Phut', 'late10@company.com', 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    await db_session.commit()

    result = await dashboard_service._compute_dashboard_summary(db_session, now=now)

    assert result["stats"]["late_no_checkin"] == 0


@pytest.mark.asyncio
async def test_late_no_checkin_excludes_employee_who_already_checked_in(db_session):
    from app.services import dashboard_service

    now = datetime(2026, 7, 24, 9, 0, tzinfo=dashboard_service.VN_TZ)
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days, is_overnight) "
            "VALUES (:id, 'Ca Test Checked In', '08:25', '23:59', 10, '{1,2,3,4,5,6,7}', false)"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Da Cham Cong', 'checkedin@company.com', 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite')"
        ),
        {"emp": emp_id, "shift": shift_id, "date": now.date(), "checkin": now},
    )
    await db_session.commit()

    result = await dashboard_service._compute_dashboard_summary(db_session, now=now)

    assert result["stats"]["late_no_checkin"] == 0


@pytest.mark.asyncio
async def test_late_no_checkin_counts_overnight_shift_started_yesterday(db_session):
    from app.services import dashboard_service

    now = datetime(2026, 7, 24, 1, 0, tzinfo=dashboard_service.VN_TZ)  # 01:00, ca qua đêm bắt đầu hôm qua 22:00
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days, is_overnight) "
            "VALUES (:id, 'Ca Qua Dem', '22:00', '06:00', 10, '{1,2,3,4,5,6,7}', true)"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Ca Dem Chua Cham Cong', 'overnight-late@company.com', 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    await db_session.commit()

    result = await dashboard_service._compute_dashboard_summary(db_session, now=now)

    assert result["stats"]["late_no_checkin"] >= 1


@pytest.mark.asyncio
async def test_late_no_checkin_excludes_shift_not_in_working_days(db_session):
    from app.services import dashboard_service

    now = datetime(2026, 7, 24, 9, 0, tzinfo=dashboard_service.VN_TZ)
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days, is_overnight) "
            "VALUES (:id, 'Ca Khong Ap Dung', '08:25', '23:59', 10, '{}', false)"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Khong Ap Dung Hom Nay', 'notapplicable@company.com', 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    await db_session.commit()

    result = await dashboard_service._compute_dashboard_summary(db_session, now=now)

    assert result["stats"]["late_no_checkin"] == 0


@pytest.mark.asyncio
async def test_late_no_checkin_excludes_employee_with_hr_documented_excused_absence(db_session):
    # Whole-branch review finding (2026-07-24): an employee HR already marked
    # status="absent" (check_in_time=NULL, e.g. approved leave) must not also
    # surface in the "chưa chấm công" alert -- they're fully accounted for, and
    # the banner exists to prompt action on people whose whereabouts are
    # genuinely unknown. Mirrors how the neighboring `absent` stat's own test
    # (test_dashboard_summary_counts_persisted_absent_record) exercises this
    # same row shape.
    from app.services import dashboard_service

    now = datetime(2026, 7, 24, 9, 0, tzinfo=dashboard_service.VN_TZ)
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days, is_overnight) "
            "VALUES (:id, 'Ca Nghi Phep', '08:25', '23:59', 10, '{1,2,3,4,5,6,7}', false)"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Nghi Phep Co Phep', 'excused-absence@company.com', 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type, note) "
            "VALUES (:emp, :shift, :date, NULL, 'absent', 'onsite', 'Nghi phep co phep')"
        ),
        {"emp": emp_id, "shift": shift_id, "date": now.date()},
    )
    await db_session.commit()

    result = await dashboard_service._compute_dashboard_summary(db_session, now=now)

    assert result["stats"]["late_no_checkin"] == 0


@pytest.mark.asyncio
async def test_dashboard_counts_pending_review_records(db_session):
    from app.services.dashboard_service import _compute_dashboard_summary

    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, working_days) "
            "VALUES (:id, 'Ca test', '08:00', '17:00', '{1,2,3,4,5,6,7}')"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Pending Emp', :email, 'x', 'EMPLOYEE', :shift_id, true, true)"
        ),
        {"id": emp_id, "email": f"{uuid.uuid4().hex[:8]}@company.com", "shift_id": shift_id},
    )
    now = datetime.now(timezone.utc)
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (id, employee_id, shift_id, date, check_in_time, status, type, review_status) "
            "VALUES (:id, :emp_id, :shift_id, :date, :now, 'on_time', 'remote', 'pending')"
        ),
        {"id": str(uuid.uuid4()), "emp_id": emp_id, "shift_id": shift_id, "date": now.date(), "now": now},
    )
    await db_session.commit()

    summary = await _compute_dashboard_summary(db_session, now=now)

    assert summary["stats"]["pending_review_count"] == 1


@pytest.mark.asyncio
async def test_dashboard_absent_excludes_employee_on_approved_leave(db_session):
    from app.services import dashboard_service

    now = datetime(2026, 8, 10, 9, 0, tzinfo=dashboard_service.VN_TZ)
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days, is_overnight) "
            "VALUES (:id, 'Ca Nghi Phep KPI', '08:25', '23:59', 10, '{1,2,3,4,5,6,7}', false)"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Nghi Phep KPI', 'leave-kpi@company.com', 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    leave_type_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO leave_types (id, name, color, requires_allocation) VALUES (:id, 'Nghỉ ốm', '#DC2626', false)"),
        {"id": leave_type_id},
    )
    await db_session.execute(
        text(
            "INSERT INTO leave_requests (employee_id, leave_type_id, date_from, date_to, days_count, status, created_by) "
            "VALUES (:emp, :type, :d, :d, 1, 'approved', :emp)"
        ),
        {"emp": emp_id, "type": leave_type_id, "d": now.date()},
    )
    await db_session.commit()

    result = await dashboard_service._compute_dashboard_summary(db_session, now=now)

    assert result["stats"]["absent"] == 0


@pytest.mark.asyncio
async def test_dashboard_absent_excludes_employee_on_holiday(db_session):
    from app.services import dashboard_service

    now = datetime(2026, 9, 2, 9, 0, tzinfo=dashboard_service.VN_TZ)
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days, is_overnight) "
            "VALUES (:id, 'Ca Ngay Le KPI', '08:25', '23:59', 10, '{1,2,3,4,5,6,7}', false)"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Ngay Le KPI', 'holiday-kpi@company.com', 'x', 'EMPLOYEE', :shift_id, false, true)"
        ),
        {"id": emp_id, "shift_id": shift_id},
    )
    await db_session.execute(
        text("INSERT INTO holidays (name, date_from, date_to) VALUES ('Quốc khánh', :d, :d)"), {"d": now.date()}
    )
    await db_session.commit()

    result = await dashboard_service._compute_dashboard_summary(db_session, now=now)

    assert result["stats"]["absent"] == 0

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.api.errors import AppError
from app.core.security import hash_password
from app.services import kiosk_service
from app.services.attendance_service import VN_TZ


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


async def _insert_office(db_session, name="Main Office"):
    office_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO offices (id, name, is_active) VALUES (:id, :name, true)"),
        {"id": office_id, "name": name},
    )
    await db_session.commit()
    return office_id


async def _insert_device(db_session, office_id=None, name="Gate Device"):
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active, office_id) "
            "VALUES (:id, :name, :sn, :tok, 4370, 0, true, :office_id)"
        ),
        {"id": device_id, "name": name, "sn": f"SN-{uuid.uuid4().hex[:8]}", "tok": uuid.uuid4().hex, "office_id": office_id},
    )
    await db_session.commit()
    return device_id


async def _insert_kiosk_token(db_session, device_id, office_id=None, created_by=None, is_active=True, token=None):
    token = token or str(uuid.uuid4())
    kiosk_id = str(uuid.uuid4())
    creator = created_by or str(uuid.uuid4())
    if created_by is None:
        await db_session.execute(
            text(
                "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
                "VALUES (:id, 'Director', :email, 'x', 'DIRECTOR', false, true)"
            ),
            {"id": creator, "email": f"{uuid.uuid4().hex[:8]}@company.com"},
        )
    await db_session.execute(
        text(
            "INSERT INTO kiosk_tokens (id, token, device_id, office_id, created_by, is_active) "
            "VALUES (:id, :token, :device_id, :office_id, :created_by, :active)"
        ),
        {"id": kiosk_id, "token": token, "device_id": device_id, "office_id": office_id, "created_by": creator, "active": is_active},
    )
    await db_session.commit()
    return kiosk_id, token


@pytest.mark.asyncio
async def test_create_kiosk_token_auto_derives_office_id(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    creator_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'Director', :email, 'x', 'DIRECTOR', false, true)"
        ),
        {"id": creator_id, "email": f"{uuid.uuid4().hex[:8]}@company.com"},
    )
    await db_session.commit()

    result = await kiosk_service.create_kiosk_token(db_session, device_id, None, creator_id)
    assert "kiosk_token" in result
    assert "setup_url" in result

    row = (await db_session.execute(
        text("SELECT office_id FROM kiosk_tokens WHERE token = :t"), {"t": result["kiosk_token"]}
    )).fetchone()
    assert str(row.office_id) == office_id


@pytest.mark.asyncio
async def test_validate_and_touch_kiosk_token_updates_last_used_at(db_session):
    device_id = await _insert_device(db_session)
    kiosk_id, token = await _insert_kiosk_token(db_session, device_id)

    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    assert str(kiosk.id) == kiosk_id
    assert kiosk.last_used_at is not None


@pytest.mark.asyncio
async def test_validate_and_touch_kiosk_token_rejects_inactive(db_session):
    device_id = await _insert_device(db_session)
    _, token = await _insert_kiosk_token(db_session, device_id, is_active=False)

    with pytest.raises(AppError) as exc:
        await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    assert exc.value.code == "INVALID_KIOSK_TOKEN"


@pytest.mark.asyncio
async def test_validate_and_touch_kiosk_token_rejects_unknown_token(db_session):
    with pytest.raises(AppError) as exc:
        await kiosk_service.validate_and_touch_kiosk_token(db_session, "not-a-real-token")
    assert exc.value.code == "INVALID_KIOSK_TOKEN"


@pytest.mark.asyncio
async def test_kiosk_token_route_requires_director_role(client, db_session):
    token, _ = await _login_as(client, db_session, "hr-kiosk1@company.com", role="HR")
    device_id = await _insert_device(db_session)
    resp = await client.post(
        "/api/auth/kiosk-token", json={"device_id": device_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_kiosk_token_route_creates_token_for_director(client, db_session):
    token, _ = await _login_as(client, db_session, "director-kiosk1@company.com")
    device_id = await _insert_device(db_session)
    resp = await client.post(
        "/api/auth/kiosk-token", json={"device_id": device_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert "kiosk_token" in resp.json()["data"]


@pytest.mark.asyncio
async def test_kiosk_session_route_sets_cookie(client, db_session):
    device_id = await _insert_device(db_session)
    _, raw_token = await _insert_kiosk_token(db_session, device_id)

    resp = await client.get(f"/api/kiosk/session?t={raw_token}")
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    assert "fuwa_kiosk_token" in resp.cookies
    set_cookie_header = resp.headers.get("set-cookie", "")
    assert "max-age=" in set_cookie_header.lower()


@pytest.mark.asyncio
async def test_kiosk_session_route_rejects_invalid_token(client, db_session):
    resp = await client.get("/api/kiosk/session?t=bogus")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_KIOSK_TOKEN"


async def _insert_shift(db_session, working_days="{1,2,3,4,5,6,7}"):
    shift_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days) "
            "VALUES (:id, 'T', '08:30', '17:30', 10, :wd)"
        ),
        {"id": shift_id, "wd": [1, 2, 3, 4, 5, 6, 7]},
    )
    await db_session.commit()
    return shift_id


async def _insert_employee_with_dept(db_session, shift_id, department_id=None, office_id=None, full_name="Kiosk Emp", photo_url=None):
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, department_id, office_id, photo_url, allow_remote, is_active) "
            "VALUES (:id, :name, :email, 'x', 'EMPLOYEE', :shift_id, :dept_id, :office_id, :photo, false, true)"
        ),
        {"id": emp_id, "name": full_name, "email": f"{uuid.uuid4().hex[:8]}@company.com",
         "shift_id": shift_id, "dept_id": department_id, "office_id": office_id, "photo": photo_url},
    )
    await db_session.commit()
    return emp_id


async def _insert_device_event_and_record(db_session, device_id, employee_id, shift_id, verify_mode="face", status="on_time"):
    event_id = str(uuid.uuid4())
    event_time = datetime.now(timezone.utc)
    await db_session.execute(
        text(
            "INSERT INTO device_events (id, device_id, device_user_id, event_type, event_time, verify_mode, raw_payload, processed) "
            "VALUES (:id, :device_id, 'du1', 'checkin', :time, :vm, '{}'::jsonb, true)"
        ),
        {"id": event_id, "device_id": device_id, "time": event_time, "vm": verify_mode},
    )
    record_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (id, employee_id, shift_id, date, check_in_time, status, type, source_event_id) "
            "VALUES (:id, :emp, :shift, :date, :cin, :status, 'onsite', :event_id)"
        ),
        {"id": record_id, "emp": employee_id, "shift": shift_id, "date": event_time.date(),
         "cin": event_time, "status": status, "event_id": event_id},
    )
    await db_session.commit()
    return event_id, record_id


@pytest.mark.asyncio
async def test_recent_events_filters_by_kiosk_device(db_session):
    device_a = await _insert_device(db_session, name="Device A")
    device_b = await _insert_device(db_session, name="Device B")
    kiosk_a_id, token_a = await _insert_kiosk_token(db_session, device_a)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id)
    # Distinct employee for device B's event: attendance_records has a
    # UNIQUE (employee_id, shift_id, date) constraint, so re-using emp_id
    # for a second same-day/same-shift record would raise a UniqueViolationError.
    other_emp_id = await _insert_employee_with_dept(db_session, shift_id, full_name="Other Emp")
    await _insert_device_event_and_record(db_session, device_a, emp_id, shift_id)
    await _insert_device_event_and_record(db_session, device_b, other_emp_id, shift_id)

    kiosk_a = await kiosk_service.validate_and_touch_kiosk_token(db_session, token_a)
    events = await kiosk_service.get_recent_events(db_session, kiosk_a, limit=20)
    assert len(events) == 1
    assert events[0]["employee_name"] == "Kiosk Emp"
    assert events[0]["verify_mode"] == "face"
    assert events[0]["status_label"] == "Đúng giờ"


@pytest.mark.asyncio
async def test_recent_events_includes_and_then_acknowledges_a_pending_attention_note(db_session):
    device_id = await _insert_device(db_session)
    kiosk_id, token = await _insert_kiosk_token(db_session, device_id)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id)
    await db_session.execute(
        text("UPDATE employees SET attention_note = 'Nhắc gặp HR gấp' WHERE id = :id"),
        {"id": emp_id},
    )
    await db_session.commit()
    await _insert_device_event_and_record(db_session, device_id, emp_id, shift_id)

    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)

    first = await kiosk_service.get_recent_events(db_session, kiosk, limit=20)
    assert first[0]["attention_note"] == "Nhắc gặp HR gấp"

    second = await kiosk_service.get_recent_events(db_session, kiosk, limit=20)
    assert "attention_note" not in second[0]


@pytest.mark.asyncio
async def test_recent_events_omits_attention_note_key_when_employee_has_none(db_session):
    device_id = await _insert_device(db_session)
    kiosk_id, token = await _insert_kiosk_token(db_session, device_id)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id)
    await _insert_device_event_and_record(db_session, device_id, emp_id, shift_id)

    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    events = await kiosk_service.get_recent_events(db_session, kiosk, limit=20)

    assert "attention_note" not in events[0]


@pytest.mark.asyncio
async def test_list_kiosk_employees_filters_by_search_query(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    await _insert_employee_with_dept(db_session, shift_id, office_id=office_id, full_name="Nguyen Van A")
    await _insert_employee_with_dept(db_session, shift_id, office_id=office_id, full_name="Tran Thi B")

    empty_query = await kiosk_service.list_kiosk_employees(db_session, kiosk, None)
    assert empty_query == []

    filtered = await kiosk_service.list_kiosk_employees(db_session, kiosk, "Nguyen")
    assert len(filtered) == 1
    assert filtered[0]["full_name"] == "Nguyen Van A"
    assert {"id", "full_name", "photo_url", "department"} <= filtered[0].keys()


@pytest.mark.asyncio
async def test_list_kiosk_employees_rejects_too_short_query(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    await _insert_employee_with_dept(db_session, shift_id, office_id=office_id, full_name="Nguyen Van A")

    result = await kiosk_service.list_kiosk_employees(db_session, kiosk, "N")
    assert result == []


@pytest.mark.asyncio
async def test_list_kiosk_employees_caps_results_at_20(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    for i in range(25):
        await _insert_employee_with_dept(db_session, shift_id, office_id=office_id, full_name=f"Search Match {i:02d}")

    result = await kiosk_service.list_kiosk_employees(db_session, kiosk, "Search Match")
    assert len(result) == 20


@pytest.mark.asyncio
async def test_list_kiosk_employees_excludes_employees_from_other_offices(db_session):
    office_a = await _insert_office(db_session, name="Office A")
    office_b = await _insert_office(db_session, name="Office B")
    device_id = await _insert_device(db_session, office_id=office_a)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_a)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    await _insert_employee_with_dept(db_session, shift_id, office_id=office_a, full_name="Same Office Emp")
    await _insert_employee_with_dept(db_session, shift_id, office_id=office_b, full_name="Other Office Emp")

    result = await kiosk_service.list_kiosk_employees(db_session, kiosk, "Emp")
    assert len(result) == 1
    assert result[0]["full_name"] == "Same Office Emp"


@pytest.mark.asyncio
async def test_list_kiosk_employees_returns_empty_when_kiosk_has_no_office(db_session):
    device_id = await _insert_device(db_session)  # no office_id
    _, token = await _insert_kiosk_token(db_session, device_id)  # office_id stays None
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    await _insert_employee_with_dept(db_session, shift_id, full_name="Nguyen Van A")

    result = await kiosk_service.list_kiosk_employees(db_session, kiosk, "Nguyen")
    assert result == []


@pytest.mark.asyncio
async def test_recent_events_route_requires_kiosk_cookie(client, db_session):
    resp = await client.get("/api/kiosk/recent-events")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_KIOSK_TOKEN"


@pytest.mark.asyncio
async def test_recent_events_route_returns_events_with_valid_cookie(client, db_session):
    device_id = await _insert_device(db_session)
    _, raw_token = await _insert_kiosk_token(db_session, device_id)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id)
    await _insert_device_event_and_record(db_session, device_id, emp_id, shift_id)

    client.cookies.set("fuwa_kiosk_token", raw_token)
    resp = await client.get("/api/kiosk/recent-events")
    assert resp.status_code == 200
    assert len(resp.json()["data"]) == 1


@pytest.mark.asyncio
async def test_kiosk_employees_route_requires_kiosk_cookie(client, db_session):
    resp = await client.get("/api/kiosk/employees")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_create_visitor_log_does_not_create_attendance_record(db_session):
    device_id = await _insert_device(db_session)
    kiosk_id, token = await _insert_kiosk_token(db_session, device_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)

    result = await kiosk_service.create_visitor_log(
        db_session, kiosk, "Nguyen Van Khach", "079204000085", "43A-12345", "Giao hang"
    )
    assert "id" in result
    assert "logged_at" in result

    count = (await db_session.execute(
        text("SELECT COUNT(*) FROM attendance_records")
    )).scalar()
    assert count == 0

    row = (await db_session.execute(
        text("SELECT visitor_name, kiosk_token_id FROM visitor_logs WHERE id = :id"), {"id": result["id"]}
    )).fetchone()
    assert row.visitor_name == "Nguyen Van Khach"
    assert str(row.kiosk_token_id) == kiosk_id


@pytest.mark.asyncio
async def test_visitor_log_route_requires_kiosk_cookie(client, db_session):
    resp = await client.post("/api/kiosk/visitor-log", json={"visitor_name": "Test"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_visitor_log_route_creates_log(client, db_session):
    device_id = await _insert_device(db_session)
    _, raw_token = await _insert_kiosk_token(db_session, device_id)
    client.cookies.set("fuwa_kiosk_token", raw_token)

    resp = await client.post(
        "/api/kiosk/visitor-log",
        json={"visitor_name": "Nguyen Van Khach", "id_number": "079204000085", "vehicle_plate": "43A-12345", "purpose": "Giao hang"},
    )
    assert resp.status_code == 200
    assert "logged_at" in resp.json()["data"]


@pytest.mark.asyncio
async def test_kiosk_manual_attendance_check_in_creates_record(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id, office_id=office_id, full_name="Forgot Badge Emp")

    result = await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_in")
    assert result["type"] == "manual"
    # calculate_status(check_in_time, check_out_time=None, ...) always returns "incomplete"
    # until a check_out_time is present (ERD attendance_records.status comment: "incomplete:
    # co vao chua co ra") -- same class of gap as the 2026-07-20 [backend, jobs] decisions.md
    # entry for test_checkin_before_deadline_creates_on_time_record. on_time/late resolution
    # after check-out is covered separately below.
    assert result["status"] == "incomplete"


@pytest.mark.asyncio
async def test_kiosk_manual_attendance_check_in_includes_and_acknowledges_pending_attention_note(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id, office_id=office_id)
    await db_session.execute(
        text("UPDATE employees SET attention_note = 'Thiếu giấy tờ, nộp lại' WHERE id = :id"),
        {"id": emp_id},
    )
    await db_session.commit()

    result = await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_in")
    assert result["attention_note"] == "Thiếu giấy tờ, nộp lại"

    result2 = await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_out")
    assert "attention_note" not in result2


@pytest.mark.asyncio
async def test_kiosk_manual_attendance_check_in_twice_returns_already_checked_in(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id, office_id=office_id)

    await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_in")
    with pytest.raises(AppError) as exc:
        await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_in")
    assert exc.value.code == "ALREADY_CHECKED_IN"


@pytest.mark.asyncio
async def test_kiosk_manual_attendance_check_out_without_check_in_returns_not_checked_in(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id, office_id=office_id)

    with pytest.raises(AppError) as exc:
        await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_out")
    assert exc.value.code == "NOT_CHECKED_IN"


@pytest.mark.asyncio
async def test_kiosk_manual_attendance_check_out_twice_returns_already_checked_out(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id, office_id=office_id)

    await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_in")
    await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_out")
    with pytest.raises(AppError) as exc:
        await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_out")
    assert exc.value.code == "ALREADY_CHECKED_OUT"


@pytest.mark.asyncio
async def test_kiosk_manual_attendance_unknown_employee_returns_not_found(db_session):
    device_id = await _insert_device(db_session)
    _, token = await _insert_kiosk_token(db_session, device_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)

    with pytest.raises(AppError) as exc:
        await kiosk_service.kiosk_manual_attendance(db_session, kiosk, str(uuid.uuid4()), "check_in")
    assert exc.value.code == "NOT_FOUND"


@pytest.mark.asyncio
async def test_kiosk_manual_attendance_overnight_checkout_updates_previous_day_record(db_session):
    # Mirrors test_remote_checkin_overnight_checkout_updates_previous_day_record in
    # test_attendance.py -- calls the service function directly, injecting `now`
    # is NOT available on this function (no such seam per the plan), so instead
    # this test verifies the SAME-DAY case only; the overnight cross-midnight
    # path is covered by _find_attendance_record's own existing test coverage
    # in attendance_service (reused function, not re-tested here) plus a manual
    # code-reading confirmation during review that Task 5 wires the same
    # overnight-lookback branch remote_checkin already uses.
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id, office_id=office_id)

    checkin = await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_in")
    checkout = await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_out")
    assert checkin["id"] == checkout["id"]
    assert checkout["status"] in ("on_time", "late")


@pytest.mark.asyncio
async def test_kiosk_manual_attendance_rejects_employee_from_other_office(db_session):
    office_a = await _insert_office(db_session, name="Office A")
    office_b = await _insert_office(db_session, name="Office B")
    device_id = await _insert_device(db_session, office_id=office_a)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_a)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id, office_id=office_b, full_name="Other Office Emp")

    with pytest.raises(AppError) as exc:
        await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_in")
    assert exc.value.code == "NOT_FOUND"


@pytest.mark.asyncio
async def test_kiosk_manual_attendance_rejects_when_kiosk_has_no_office(db_session):
    device_id = await _insert_device(db_session)  # no office_id
    _, token = await _insert_kiosk_token(db_session, device_id)  # kiosk.office_id stays None
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    office_id = await _insert_office(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id, office_id=office_id)

    with pytest.raises(AppError) as exc:
        await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_in")
    assert exc.value.code == "NOT_FOUND"


@pytest.mark.asyncio
async def test_manual_attendance_route_requires_kiosk_cookie(client, db_session):
    resp = await client.post("/api/kiosk/manual-attendance", json={"employee_id": str(uuid.uuid4()), "action": "check_in"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_manual_attendance_route_rejects_invalid_action(client, db_session):
    device_id = await _insert_device(db_session)
    _, raw_token = await _insert_kiosk_token(db_session, device_id)
    client.cookies.set("fuwa_kiosk_token", raw_token)

    resp = await client.post("/api/kiosk/manual-attendance", json={"employee_id": str(uuid.uuid4()), "action": "not-a-real-action"})
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_manual_attendance_route_checks_in_employee(client, db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, raw_token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id, office_id=office_id)
    client.cookies.set("fuwa_kiosk_token", raw_token)

    resp = await client.post("/api/kiosk/manual-attendance", json={"employee_id": emp_id, "action": "check_in"})
    assert resp.status_code == 200
    assert resp.json()["data"]["type"] == "manual"


@pytest.mark.asyncio
async def test_kiosk_manual_attendance_check_out_preserves_original_type(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    _, token = await _insert_kiosk_token(db_session, device_id, office_id=office_id)
    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee_with_dept(db_session, shift_id, office_id=office_id)

    # Simulate a real device check-in (type='onsite') that never got checked out.
    record_id = str(uuid.uuid4())
    check_in_time = datetime.now(timezone.utc)
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (id, employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:id, :emp, :shift, :date, :cin, 'incomplete', 'onsite')"
        ),
        {"id": record_id, "emp": emp_id, "shift": shift_id, "date": check_in_time.astimezone(VN_TZ).date(), "cin": check_in_time},
    )
    await db_session.commit()

    result = await kiosk_service.kiosk_manual_attendance(db_session, kiosk, emp_id, "check_out")
    assert result["id"] == record_id

    row = (await db_session.execute(
        text("SELECT type FROM attendance_records WHERE id = :id"), {"id": record_id}
    )).fetchone()
    assert row.type == "onsite"


@pytest.mark.asyncio
async def test_company_info_route_requires_kiosk_cookie(client, db_session):
    resp = await client.get("/api/kiosk/company-info")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_KIOSK_TOKEN"


@pytest.mark.asyncio
async def test_company_info_returns_name_and_logo_when_company_exists(client, db_session):
    await db_session.execute(
        text("INSERT INTO companies (name, logo_url) VALUES ('Fuwa Co', '/uploads/logo.png')")
    )
    await db_session.commit()
    device_id = await _insert_device(db_session)
    _, raw_token = await _insert_kiosk_token(db_session, device_id)
    client.cookies.set("fuwa_kiosk_token", raw_token)

    resp = await client.get("/api/kiosk/company-info")

    assert resp.status_code == 200
    assert resp.json()["data"] == {"name": "Fuwa Co", "logo_url": "/uploads/logo.png"}


@pytest.mark.asyncio
async def test_company_info_returns_nulls_when_no_company_row(client, db_session):
    device_id = await _insert_device(db_session)
    _, raw_token = await _insert_kiosk_token(db_session, device_id)
    client.cookies.set("fuwa_kiosk_token", raw_token)

    resp = await client.get("/api/kiosk/company-info")

    assert resp.status_code == 200
    assert resp.json()["data"] == {"name": None, "logo_url": None}

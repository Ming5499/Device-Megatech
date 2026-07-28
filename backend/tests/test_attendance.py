import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.core.security import hash_password
from app.services import attendance_service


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


async def _insert_shift(db_session, working_days="{1,2,3,4,5,6,7}", start="00:00", end="23:59", tolerance=600, is_overnight=False):
    shift_id = str(uuid.uuid4())
    start_time = datetime.strptime(start, "%H:%M").time()
    end_time = datetime.strptime(end, "%H:%M").time()
    wd_list = [int(d) for d in working_days.strip("{}").split(",") if d]
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, tolerance_minutes, working_days, is_overnight) "
            "VALUES (:id, 'Test Shift', :start, :end, :tol, :wd, :overnight)"
        ),
        {"id": shift_id, "start": start_time, "end": end_time, "tol": tolerance, "wd": wd_list, "overnight": is_overnight},
    )
    await db_session.commit()
    return shift_id


async def _insert_employee(db_session, shift_id, full_name="Test Employee", email=None, device_user_id=None):
    emp_id = str(uuid.uuid4())
    email = email or f"{uuid.uuid4().hex[:8]}@company.com"
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, device_user_id, allow_remote, is_active) "
            "VALUES (:id, :name, :email, 'x', 'EMPLOYEE', :shift_id, :duid, false, true)"
        ),
        {"id": emp_id, "name": full_name, "email": email, "shift_id": shift_id, "duid": device_user_id},
    )
    await db_session.commit()
    return emp_id


@pytest.mark.asyncio
async def test_daily_shows_real_record_for_employee_with_checkin(client, db_session):
    token, _ = await _login_as(client, db_session, "director-daily1@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Co Checkin")
    today = date.today()
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite')"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    await db_session.commit()

    response = await client.get(
        "/api/attendance/daily", params={"date": today.isoformat()}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    rows = response.json()["data"]
    row = next(r for r in rows if r["employee"]["full_name"] == "Co Checkin")
    assert row["status"] == "on_time"
    assert row["id"] is not None


@pytest.mark.asyncio
async def test_daily_synthesizes_absent_for_working_day_no_checkin(client, db_session):
    token, _ = await _login_as(client, db_session, "director-daily2@company.com")
    shift_id = await _insert_shift(db_session)
    await _insert_employee(db_session, shift_id, full_name="Vang Mat")
    today = date.today()

    response = await client.get(
        "/api/attendance/daily", params={"date": today.isoformat()}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    rows = response.json()["data"]
    row = next(r for r in rows if r["employee"]["full_name"] == "Vang Mat")
    assert row["status"] == "absent"
    assert row["id"] is None


@pytest.mark.asyncio
async def test_daily_omits_employee_on_day_off(client, db_session):
    token, _ = await _login_as(client, db_session, "director-daily3@company.com")
    shift_id = await _insert_shift(db_session, working_days="{}")
    await _insert_employee(db_session, shift_id, full_name="Ngay Nghi")
    today = date.today()

    response = await client.get(
        "/api/attendance/daily", params={"date": today.isoformat()}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    rows = response.json()["data"]
    assert not any(r["employee"]["full_name"] == "Ngay Nghi" for r in rows)


@pytest.mark.asyncio
async def test_daily_shows_historical_record_after_employee_reassigned_to_different_shift(client, db_session):
    # docs/fuwa_ams_erd.sql: attendance_records.shift_id is a snapshot at check-in time and must
    # not be reinterpreted against the employee's *current* shift. Old shift covers today
    # (working_days=all 7); new shift explicitly does NOT (working_days="{}") -- if shift
    # context were wrongly resolved from the employee's current assignment, this record would
    # be silently dropped (working-day gate) instead of shown under its original shift.
    token, _ = await _login_as(client, db_session, "director-daily4@company.com")
    old_shift_id = await _insert_shift(db_session, working_days="{1,2,3,4,5,6,7}")
    new_shift_id = await _insert_shift(db_session, working_days="{}")
    emp_id = await _insert_employee(db_session, old_shift_id, full_name="Da Doi Ca")
    today = date.today()
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite')"
        ),
        {"emp": emp_id, "shift": old_shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    await db_session.execute(
        text("UPDATE employees SET shift_id = :new_shift WHERE id = :id"), {"new_shift": new_shift_id, "id": emp_id}
    )
    await db_session.commit()

    response = await client.get(
        "/api/attendance/daily", params={"date": today.isoformat()}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    rows = response.json()["data"]
    row = next(r for r in rows if r["employee"]["full_name"] == "Da Doi Ca")
    assert row["id"] is not None
    assert row["status"] == "on_time"


@pytest.mark.asyncio
async def test_daily_self_service_only_sees_own_record(client, db_session):
    shift_id = await _insert_shift(db_session)
    today = date.today()

    other_emp_id = await _insert_employee(db_session, shift_id, full_name="Nguoi Khac")
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite')"
        ),
        {"emp": other_emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    await db_session.commit()

    token, self_emp_id = await _login_as(client, db_session, "self-daily@company.com", role="EMPLOYEE")
    await db_session.execute(text("UPDATE employees SET shift_id = :shift WHERE id = :id"), {"shift": shift_id, "id": self_emp_id})
    await db_session.commit()

    response = await client.get(
        "/api/attendance/daily", params={"date": today.isoformat()}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    rows = response.json()["data"]
    assert all(r["employee"]["id"] == self_emp_id for r in rows)
    assert not any(r["employee"]["id"] == other_emp_id for r in rows)


@pytest.mark.asyncio
async def test_daily_listing_includes_review_status_for_remote_record(client, db_session):
    token, _ = await _login_as(client, db_session, "director-daily-review1@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Remote Daily")
    today = date.today()
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type, review_status) "
            "VALUES (:emp, :shift, :date, :checkin, 'incomplete', 'remote', 'pending')"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    await db_session.commit()

    response = await client.get(
        "/api/attendance/daily", params={"date": today.isoformat()}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    rows = response.json()["data"]
    row = next(r for r in rows if r["employee"]["full_name"] == "Remote Daily")
    assert row["type"] == "remote"
    assert row["review_status"] == "pending"


@pytest.mark.asyncio
async def test_daily_listing_review_status_is_null_for_onsite_and_absent_rows(client, db_session):
    token, _ = await _login_as(client, db_session, "director-daily-review2@company.com")
    shift_id = await _insert_shift(db_session)
    onsite_emp_id = await _insert_employee(db_session, shift_id, full_name="Onsite Daily")
    await _insert_employee(db_session, shift_id, full_name="Absent Daily")
    today = date.today()
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite')"
        ),
        {"emp": onsite_emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    await db_session.commit()

    response = await client.get(
        "/api/attendance/daily", params={"date": today.isoformat()}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    rows = response.json()["data"]
    onsite_row = next(r for r in rows if r["employee"]["full_name"] == "Onsite Daily")
    absent_row = next(r for r in rows if r["employee"]["full_name"] == "Absent Daily")
    assert onsite_row["review_status"] is None
    assert absent_row["id"] is None
    assert absent_row["review_status"] is None


@pytest.mark.asyncio
async def test_calendar_includes_record_id_and_synthesized_absent(client, db_session):
    token, _ = await _login_as(client, db_session, "director-cal1@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Lich Thang")
    today = date.today()
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite')"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    await db_session.commit()

    response = await client.get(
        "/api/attendance/calendar",
        params={"month": today.month, "year": today.year},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["month"] == today.month
    assert data["year"] == today.year
    emp_entry = next(e for e in data["employees"] if e["full_name"] == "Lich Thang")
    today_cell = emp_entry["calendar"][today.isoformat()]
    assert today_cell["status"] == "on_time"
    assert today_cell["id"] is not None
    assert today.day in data["working_days"]


@pytest.mark.asyncio
async def test_calendar_self_service_ignores_emp_id_param(client, db_session):
    shift_id = await _insert_shift(db_session)
    today = date.today()
    other_emp_id = await _insert_employee(db_session, shift_id, full_name="Khac Lich")

    token, self_emp_id = await _login_as(client, db_session, "self-cal@company.com", role="EMPLOYEE")
    await db_session.execute(text("UPDATE employees SET shift_id = :shift WHERE id = :id"), {"shift": shift_id, "id": self_emp_id})
    await db_session.commit()

    response = await client.get(
        "/api/attendance/calendar",
        params={"month": today.month, "year": today.year, "emp_id": other_emp_id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    employee_ids = [e["id"] for e in response.json()["data"]["employees"]]
    assert other_emp_id not in employee_ids


@pytest.mark.asyncio
async def test_get_detail_returns_full_record(client, db_session):
    token, _ = await _login_as(client, db_session, "director-detail1@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Chi Tiet")
    today = date.today()
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite') RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["employee"]["full_name"] == "Chi Tiet"
    assert data["status"] == "on_time"
    assert data["type"] == "onsite"
    assert data["review_status"] is None
    assert data["check_in_photo_url"] is None
    assert data["check_out_photo_url"] is None


@pytest.mark.asyncio
async def test_get_detail_not_found_returns_404(client, db_session):
    token, _ = await _login_as(client, db_session, "director-detail2@company.com")

    response = await client.get(
        f"/api/attendance/{uuid.uuid4()}", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_detail_includes_matched_location_when_check_in_within_radius(client, db_session):
    token, _ = await _login_as(client, db_session, "director-detail-range1@company.com")
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session)
    await _insert_office(db_session, latitude=16.0678, longitude=108.2208)
    emp_id = await _insert_employee(db_session, shift_id, full_name="GPS In Range")
    today = date.today()
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type, "
            "check_in_lat, check_in_lng, review_status) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'remote', :lat, :lng, 'approved') RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc), "lat": 16.0678, "lng": 108.2208},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    location = response.json()["data"]["location"]
    assert location["matched_location"] == {"name": "Test Office", "type": "office"}
    assert location["distance_meters"] == 0
    assert location["gps_radius_meters"] == 100


@pytest.mark.asyncio
async def test_get_detail_hides_matched_location_but_keeps_distance_when_out_of_radius(client, db_session):
    # Regression: previously matched_location was returned unconditionally (the nearest
    # candidate even when out of range), misleading an HR reviewer deciding approve/reject
    # on a pending record into thinking the check-in was near a real, valid location.
    token, _ = await _login_as(client, db_session, "director-detail-range2@company.com")
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session)
    await _insert_office(db_session, latitude=16.0678, longitude=108.2208)
    emp_id = await _insert_employee(db_session, shift_id, full_name="GPS Out Of Range")
    today = date.today()
    # ~0.01 degree latitude difference is ~1113m away -- well outside a 100m radius.
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type, "
            "check_in_lat, check_in_lng, review_status) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'remote', :lat, :lng, 'pending') RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc), "lat": 16.0778, "lng": 108.2208},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    location = response.json()["data"]["location"]
    assert location["matched_location"] is None
    assert location["distance_meters"] > 100
    assert location["gps_radius_meters"] == 100


@pytest.mark.asyncio
async def test_get_detail_employee_viewing_others_record_returns_403(client, db_session):
    shift_id = await _insert_shift(db_session)
    other_emp_id = await _insert_employee(db_session, shift_id, full_name="Nguoi Khac Detail")
    today = date.today()
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite') RETURNING id"
        ),
        {"emp": other_emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    token, _ = await _login_as(client, db_session, "self-detail@company.com", role="EMPLOYEE")

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_get_detail_includes_location_for_remote_record_with_office(client, db_session):
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session)
    office_id = await _insert_office(db_session, latitude=16.0678, longitude=108.2208, gps_radius_meters=200)
    emp_id, _ = await _insert_remote_employee(db_session, shift_id, office_id, full_name="GPS Remote")
    token, _ = await _login_as(client, db_session, "director-gps1@company.com")
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type, check_in_lat, check_in_lng) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'remote', 16.0680, 108.2210) RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": date.today(), "checkin": datetime.now(timezone.utc)},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    location = response.json()["data"]["location"]
    assert location["check_in_lat"] == pytest.approx(16.0680)
    assert location["check_in_lng"] == pytest.approx(108.2210)
    assert location["check_out_lat"] is None
    assert location["check_out_lng"] is None
    assert location["matched_location"] == {"name": "Test Office", "type": "office"}


@pytest.mark.asyncio
async def test_get_detail_location_is_null_for_onsite_record(client, db_session):
    token, _ = await _login_as(client, db_session, "director-gps2@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Onsite Person")
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite') RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": date.today(), "checkin": datetime.now(timezone.utc)},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["data"]["location"] is None


@pytest.mark.asyncio
async def test_get_detail_location_matched_location_is_null_when_no_candidates_exist(client, db_session):
    # Matching is now company-wide (find_nearest_location over all active offices +
    # approved checkin_locations) rather than keyed off the employee's assigned office_id --
    # with zero offices/checkin_locations in the DB at all, there is simply nothing to match.
    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "director-gps3@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="No Office Remote")
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type, check_in_lat, check_in_lng) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'remote', 16.05, 108.20) RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": date.today(), "checkin": datetime.now(timezone.utc)},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    location = response.json()["data"]["location"]
    assert location["check_in_lat"] == pytest.approx(16.05)
    assert location["matched_location"] is None


@pytest.mark.asyncio
async def test_get_detail_location_matched_location_is_null_when_office_has_no_coordinates(client, db_session):
    # find_nearest_location excludes offices missing lat/lng from its candidate set entirely,
    # so an office with a latitude but no longitude never becomes a match.
    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "director-gps5@company.com")
    shift_id = await _insert_shift(db_session)
    office_id = await _insert_office(db_session, latitude=16.05, longitude=None, gps_radius_meters=None)
    emp_id, _ = await _insert_remote_employee(db_session, shift_id, office_id, full_name="No Coords Remote")
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type, check_in_lat, check_in_lng) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'remote', 16.05, 108.20) RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": date.today(), "checkin": datetime.now(timezone.utc)},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    location = response.json()["data"]["location"]
    assert location["check_in_lat"] == pytest.approx(16.05)
    assert location["matched_location"] is None


@pytest.mark.asyncio
async def test_get_detail_location_includes_check_out_coordinates_after_checkout(client, db_session):
    await _insert_company(db_session, gps_radius_meters=150)
    shift_id = await _insert_shift(db_session)
    office_id = await _insert_office(db_session, latitude=21.0285, longitude=105.8542, gps_radius_meters=None)
    emp_id, _ = await _insert_remote_employee(db_session, shift_id, office_id, full_name="Fallback Remote")
    token, _ = await _login_as(client, db_session, "director-gps4@company.com")
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records "
            "(employee_id, shift_id, date, check_in_time, check_out_time, status, type, "
            "check_in_lat, check_in_lng, check_out_lat, check_out_lng) "
            "VALUES (:emp, :shift, :date, :checkin, :checkout, 'on_time', 'remote', "
            "21.03, 105.85, 21.031, 105.851) RETURNING id"
        ),
        {
            "emp": emp_id, "shift": shift_id, "date": date.today(),
            "checkin": datetime.now(timezone.utc) - timedelta(hours=1),
            "checkout": datetime.now(timezone.utc),
        },
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    location = response.json()["data"]["location"]
    assert location["check_out_lat"] == pytest.approx(21.031)
    assert location["check_out_lng"] == pytest.approx(105.851)


@pytest.mark.asyncio
async def test_patch_updates_times_and_recalculates_status(client, db_session):
    token, director_id = await _login_as(client, db_session, "director-patch1@company.com")
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Sua Gio")
    today = date.today()
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, status, type) "
            "VALUES (:emp, :shift, :date, 'incomplete', 'onsite') RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    check_in = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc).replace(hour=1, minute=20)
    check_out = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc).replace(hour=10, minute=30)

    response = await client.patch(
        f"/api/attendance/{record_id}",
        json={"check_in_time": check_in.isoformat(), "check_out_time": check_out.isoformat(), "note": "Sua thu cong"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["note"] == "Sua thu cong"

    audit_result = await db_session.execute(
        text("SELECT action, changed_by FROM audit_logs WHERE record_id = :id"), {"id": record_id}
    )
    audit_row = audit_result.fetchone()
    assert audit_row.action == "UPDATE"
    assert str(audit_row.changed_by) == director_id


@pytest.mark.asyncio
async def test_patch_invalid_time_range_returns_400(client, db_session):
    token, _ = await _login_as(client, db_session, "director-patch2@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Gio Sai")
    today = date.today()
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, status, type) "
            "VALUES (:emp, :shift, :date, 'incomplete', 'onsite') RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    check_in = datetime.now(timezone.utc)
    check_out = check_in - timedelta(hours=1)

    response = await client.patch(
        f"/api/attendance/{record_id}",
        json={"check_in_time": check_in.isoformat(), "check_out_time": check_out.isoformat()},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_TIME_RANGE"


@pytest.mark.asyncio
async def test_patch_employee_role_forbidden(client, db_session):
    token, _ = await _login_as(client, db_session, "self-patch@company.com", role="EMPLOYEE")

    response = await client.patch(
        f"/api/attendance/{uuid.uuid4()}", json={"note": "x"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_patch_naive_datetime_returns_422(client, db_session):
    token, _ = await _login_as(client, db_session, "director-patch-naive@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Gio Naive")
    today = date.today()
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, status, type) "
            "VALUES (:emp, :shift, :date, 'incomplete', 'onsite') RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    # Send naive datetime (no tzinfo) - should be rejected at schema boundary
    naive_datetime = datetime.now().isoformat()

    response = await client.patch(
        f"/api/attendance/{record_id}",
        json={"check_in_time": naive_datetime},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_manual_creates_record_with_manual_type(client, db_session):
    token, director_id = await _login_as(client, db_session, "director-manual1@company.com")
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Thu Cong")
    today = date.today()
    check_in = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc).replace(hour=1, minute=20)

    response = await client.post(
        "/api/attendance/manual",
        json={
            "employee_id": emp_id,
            "shift_id": shift_id,
            "date": today.isoformat(),
            "check_in_time": check_in.isoformat(),
            "note": "May cham cong hong",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["type"] == "manual"

    audit_result = await db_session.execute(
        text("SELECT action, changed_by FROM audit_logs WHERE record_id = :id"), {"id": body["id"]}
    )
    audit_row = audit_result.fetchone()
    assert audit_row.action == "INSERT"
    assert str(audit_row.changed_by) == director_id


@pytest.mark.asyncio
async def test_manual_duplicate_record_returns_409(client, db_session):
    token, _ = await _login_as(client, db_session, "director-manual2@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Trung Lap")
    today = date.today()
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, status, type) "
            "VALUES (:emp, :shift, :date, 'absent', 'onsite')"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today},
    )
    await db_session.commit()

    response = await client.post(
        "/api/attendance/manual",
        json={"employee_id": emp_id, "shift_id": shift_id, "date": today.isoformat()},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DUPLICATE_RECORD"


@pytest.mark.asyncio
async def test_manual_unknown_shift_returns_404(client, db_session):
    token, _ = await _login_as(client, db_session, "director-manual3@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Ca Sai")

    response = await client.post(
        "/api/attendance/manual",
        json={"employee_id": emp_id, "shift_id": str(uuid.uuid4()), "date": date.today().isoformat()},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_manual_invalid_time_range_returns_400(client, db_session):
    token, _ = await _login_as(client, db_session, "director-manual-timerange@company.com")
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Gio Sai Manual")
    today = date.today()

    check_in = datetime.now(timezone.utc)
    check_out = check_in - timedelta(hours=1)

    response = await client.post(
        "/api/attendance/manual",
        json={
            "employee_id": emp_id,
            "shift_id": shift_id,
            "date": today.isoformat(),
            "check_in_time": check_in.isoformat(),
            "check_out_time": check_out.isoformat(),
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_TIME_RANGE"


@pytest.mark.asyncio
async def test_manual_unknown_employee_returns_404(client, db_session):
    token, _ = await _login_as(client, db_session, "director-manual-unknown-emp@company.com")
    shift_id = await _insert_shift(db_session)

    response = await client.post(
        "/api/attendance/manual",
        json={"employee_id": str(uuid.uuid4()), "shift_id": shift_id, "date": date.today().isoformat()},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_manual_naive_datetime_returns_422(client, db_session):
    token, _ = await _login_as(client, db_session, "director-manual-naive@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Manual Naive")
    today = date.today()

    # Send naive datetime (no tzinfo) - should be rejected at schema boundary
    naive_datetime = datetime.now().isoformat()

    response = await client.post(
        "/api/attendance/manual",
        json={
            "employee_id": emp_id,
            "shift_id": shift_id,
            "date": today.isoformat(),
            "check_in_time": naive_datetime,
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422


def test_haversine_distance_zero_for_same_point():
    assert attendance_service.haversine_distance_meters(16.0678, 108.2208, 16.0678, 108.2208) == 0


def test_haversine_distance_approximately_correct_for_known_separation():
    # ~0.001 degree latitude difference is ~111.32 meters at any longitude.
    distance = attendance_service.haversine_distance_meters(16.0678, 108.2208, 16.0688, 108.2208)
    assert 105 < distance < 115


async def _insert_company(db_session, gps_radius_meters=100):
    company_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO companies (id, name, timezone, gps_radius_meters, default_work_days, "
            "default_start_time, default_end_time, default_tolerance_min) "
            "VALUES (:id, 'Test Co', 'Asia/Ho_Chi_Minh', :radius, '{1,2,3,4,5}', '08:30', '17:30', 10)"
        ),
        {"id": company_id, "radius": gps_radius_meters},
    )
    await db_session.commit()
    return company_id


async def _insert_office(db_session, latitude=16.0678, longitude=108.2208, gps_radius_meters=None):
    office_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO offices (id, name, latitude, longitude, gps_radius_meters, is_active) "
            "VALUES (:id, 'Test Office', :lat, :lng, :radius, true)"
        ),
        {"id": office_id, "lat": latitude, "lng": longitude, "radius": gps_radius_meters},
    )
    await db_session.commit()
    return office_id


async def _insert_remote_employee(db_session, shift_id, office_id, full_name="Remote Emp", allow_remote=True):
    emp_id = str(uuid.uuid4())
    email = f"{uuid.uuid4().hex[:8]}@company.com"
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, office_id, allow_remote, is_active) "
            "VALUES (:id, :name, :email, :hash, 'EMPLOYEE', :shift_id, :office_id, :remote, true)"
        ),
        {"id": emp_id, "name": full_name, "email": email, "hash": hash_password("Secret@123"),
         "shift_id": shift_id, "office_id": office_id, "remote": allow_remote},
    )
    await db_session.commit()
    return emp_id, email


async def _login_remote_employee(client, email):
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return resp.json()["data"]["access_token"]


import io

from PIL import Image


def _fake_selfie() -> io.BytesIO:
    buf = io.BytesIO()
    Image.new("RGB", (10, 10), color="red").save(buf, format="JPEG")
    buf.seek(0)
    return buf


def _selfie_upload_file():
    from fastapi import UploadFile
    return UploadFile(filename="selfie.jpg", file=_fake_selfie())


@pytest.mark.asyncio
async def test_remote_checkin_creates_record_when_near_office(client, db_session):
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session, latitude=16.0678, longitude=108.2208)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)

    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208", "accuracy": "10.0"},
        files={"photo": ("selfie.jpg", _fake_selfie(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["action"] == "check_in"
    assert body["distance_meters"] == 0
    assert body["matched_location"] == {"name": "Test Office", "type": "office"}
    assert body["review_status"] == "approved"


@pytest.mark.asyncio
async def test_remote_checkin_out_of_range_still_creates_record_as_pending(client, db_session):
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session, latitude=16.0678, longitude=108.2208, gps_radius_meters=100)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)

    # ~0.01 degree latitude difference is ~1113m away -- well outside a 100m radius.
    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0778", "longitude": "108.2208"},
        files={"photo": ("selfie.jpg", _fake_selfie(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["review_status"] == "pending"
    assert body["matched_location"] is None
    assert body["distance_meters"] > 100


@pytest.mark.asyncio
async def test_remote_checkin_matches_any_active_office_not_just_assigned(client, db_session):
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    assigned_office_id = await _insert_office(db_session, latitude=10.0, longitude=106.0)
    other_office_id = await _insert_office(db_session, latitude=16.0678, longitude=108.2208)
    _, email = await _insert_remote_employee(db_session, shift_id, assigned_office_id)
    token = await _login_remote_employee(client, email)

    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208"},
        files={"photo": ("selfie.jpg", _fake_selfie(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["review_status"] == "approved"
    assert body["distance_meters"] == 0


@pytest.mark.asyncio
async def test_remote_checkin_ignores_office_without_coordinates(client, db_session):
    # OFFICE_NO_COORDINATES used to be a hard error (single-office matching); now that matching
    # is company-wide, an office with no lat/lng is simply excluded from the candidate set.
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session, latitude=None, longitude=None)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)

    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208"},
        files={"photo": ("selfie.jpg", _fake_selfie(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["review_status"] == "pending"
    assert response.json()["data"]["matched_location"] is None


@pytest.mark.asyncio
async def test_remote_checkin_matches_approved_checkin_location(client, db_session):
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id=None)
    token = await _login_remote_employee(client, email)
    hr_token, _ = await _login_as(client, db_session, "hr_loc@company.com", role="HR")
    await client.post(
        "/api/checkin-locations",
        json={"name": "Khách hàng ABC", "latitude": 16.0678, "longitude": 108.2208},
        headers={"Authorization": f"Bearer {hr_token}"},
    )

    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208"},
        files={"photo": ("selfie.jpg", _fake_selfie(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["matched_location"] == {"name": "Khách hàng ABC", "type": "checkin_location"}
    assert body["review_status"] == "approved"


@pytest.mark.asyncio
async def test_remote_checkin_ignores_pending_checkin_location(client, db_session):
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id=None)
    token = await _login_remote_employee(client, email)
    await client.post(
        "/api/attendance/register-location",
        json={"name": "Chưa duyệt", "latitude": 16.0678, "longitude": 108.2208},
        headers={"Authorization": f"Bearer {token}"},
    )

    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208"},
        files={"photo": ("selfie.jpg", _fake_selfie(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["review_status"] == "pending"


@pytest.mark.asyncio
async def test_remote_checkin_second_call_checks_out_and_saves_checkout_gps(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)
    headers = {"Authorization": f"Bearer {token}"}
    form = {"latitude": "16.0678", "longitude": "108.2208"}

    await client.post("/api/attendance/remote-checkin", data=form, files={"photo": ("s.jpg", _fake_selfie(), "image/jpeg")}, headers=headers)
    response = await client.post("/api/attendance/remote-checkin", data=form, files={"photo": ("s.jpg", _fake_selfie(), "image/jpeg")}, headers=headers)

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["action"] == "check_out"
    assert body["review_status"] == "approved"

    record_id = body["id"]
    row = (await db_session.execute(
        text("SELECT check_out_lat, check_out_photo_url FROM attendance_records WHERE id = :id"), {"id": record_id}
    )).one()
    assert row.check_out_lat is not None
    assert row.check_out_photo_url is not None


@pytest.mark.asyncio
async def test_remote_checkin_checkout_out_of_range_downgrades_to_pending(client, db_session):
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session, latitude=16.0678, longitude=108.2208, gps_radius_meters=100)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)
    headers = {"Authorization": f"Bearer {token}"}

    await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208"},
        files={"photo": ("s.jpg", _fake_selfie(), "image/jpeg")},
        headers=headers,
    )
    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0778", "longitude": "108.2208"},
        files={"photo": ("s.jpg", _fake_selfie(), "image/jpeg")},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["data"]["review_status"] == "pending"


@pytest.mark.asyncio
async def test_remote_checkin_checkout_on_onsite_record_leaves_new_fields_null(client, db_session):
    # An employee who checked IN via the ZKTeco device (type='onsite') and checks OUT via the
    # remote app must not have review_status/check_out_photo_url/GPS written onto that record --
    # the ERD documents those columns as remote-only, NULL for onsite/manual. The pre-existing
    # cross-type closure (onsite check-in closed out remotely) must still work.
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session, latitude=16.0678, longitude=108.2208)
    emp_id, email = await _insert_remote_employee(db_session, shift_id, office_id)
    today = date.today()
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'onsite') RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": today, "checkin": datetime.now(timezone.utc)},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()
    token = await _login_remote_employee(client, email)

    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208"},
        files={"photo": ("s.jpg", _fake_selfie(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["action"] == "check_out"

    row = (await db_session.execute(
        text(
            "SELECT review_status, check_out_photo_url, check_out_time FROM attendance_records WHERE id = :id"
        ),
        {"id": record_id},
    )).one()
    assert row.review_status is None
    assert row.check_out_photo_url is None
    assert row.check_out_time is not None


@pytest.mark.asyncio
async def test_remote_checkin_checkout_never_overrides_hr_rejection(client, db_session):
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session, latitude=16.0678, longitude=108.2208)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)
    headers = {"Authorization": f"Bearer {token}"}

    checkin_resp = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208"},
        files={"photo": ("s.jpg", _fake_selfie(), "image/jpeg")},
        headers=headers,
    )
    record_id = checkin_resp.json()["data"]["id"]
    await db_session.execute(
        text("UPDATE attendance_records SET review_status = 'rejected' WHERE id = :id"), {"id": record_id}
    )
    await db_session.commit()

    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208"},
        files={"photo": ("s.jpg", _fake_selfie(), "image/jpeg")},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["action"] == "check_out"
    assert body["review_status"] == "rejected"


@pytest.mark.asyncio
async def test_remote_checkin_checkout_in_range_does_not_upgrade_pending_checkin(client, db_session):
    await _insert_company(db_session, gps_radius_meters=100)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session, latitude=16.0678, longitude=108.2208, gps_radius_meters=100)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)
    headers = {"Authorization": f"Bearer {token}"}

    # Check-in out of range (~1113m away) -> pending.
    checkin_resp = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0778", "longitude": "108.2208"},
        files={"photo": ("s.jpg", _fake_selfie(), "image/jpeg")},
        headers=headers,
    )
    assert checkin_resp.json()["data"]["review_status"] == "pending"

    # Check-out in range -- should NOT be silently upgraded to approved.
    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208"},
        files={"photo": ("s.jpg", _fake_selfie(), "image/jpeg")},
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["data"]["review_status"] == "pending"


@pytest.mark.asyncio
async def test_remote_checkin_third_call_returns_409(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)
    headers = {"Authorization": f"Bearer {token}"}
    form = {"latitude": "16.0678", "longitude": "108.2208"}
    files = {"photo": ("s.jpg", _fake_selfie(), "image/jpeg")}

    await client.post("/api/attendance/remote-checkin", data=form, files=files, headers=headers)
    await client.post("/api/attendance/remote-checkin", data=form, files=files, headers=headers)
    response = await client.post("/api/attendance/remote-checkin", data=form, files=files, headers=headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ALREADY_CHECKED_OUT"


@pytest.mark.asyncio
async def test_remote_checkin_rejects_when_allow_remote_false(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session)
    office_id = await _insert_office(db_session)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id, allow_remote=False)
    token = await _login_remote_employee(client, email)

    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208"},
        files={"photo": ("s.jpg", _fake_selfie(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "REMOTE_NOT_ALLOWED"


@pytest.mark.asyncio
async def test_remote_checkin_rejects_invalid_photo(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session)
    office_id = await _insert_office(db_session)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)

    response = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0678", "longitude": "108.2208"},
        files={"photo": ("not-image.txt", io.BytesIO(b"hello"), "text/plain")},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_FILE"


@pytest.mark.asyncio
async def test_remote_checkin_overnight_checkout_updates_previous_day_record(client, db_session):
    # Calls the service function directly (bypassing the HTTP layer) because remote_checkin
    # always uses real wall-clock time for check-in/check-out via the API -- there is no way
    # to make two live HTTP calls land on different calendar days within a fast test. `now`
    # is a test-only seam; the route never passes it.
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session, start="20:00", end="08:00", tolerance=15, is_overnight=True)
    office_id = await _insert_office(db_session)
    emp_id, _ = await _insert_remote_employee(db_session, shift_id, office_id)

    checkin_at = datetime(2026, 7, 20, 13, 5, tzinfo=timezone.utc)  # 20:05 VN on 2026-07-20
    checkout_at = datetime(2026, 7, 21, 0, 50, tzinfo=timezone.utc)  # 07:50 VN on 2026-07-21

    await attendance_service.remote_checkin(db_session, emp_id, 16.0678, 108.2208, None, _selfie_upload_file(), now=checkin_at)
    result = await attendance_service.remote_checkin(db_session, emp_id, 16.0678, 108.2208, None, _selfie_upload_file(), now=checkout_at)

    assert result["action"] == "check_out"
    rows = (await db_session.execute(
        text("SELECT date FROM attendance_records WHERE employee_id = :id"), {"id": emp_id}
    )).fetchall()
    assert len(rows) == 1
    assert rows[0].date == date(2026, 7, 20)


@pytest.mark.asyncio
async def test_hr_approves_pending_review(client, db_session):
    await _insert_company(db_session, gps_radius_meters=10)
    shift_id = await _insert_shift(db_session, start="08:30", end="17:30", tolerance=10)
    office_id = await _insert_office(db_session, latitude=16.0678, longitude=108.2208, gps_radius_meters=10)
    _, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)
    checkin = await client.post(
        "/api/attendance/remote-checkin",
        data={"latitude": "16.0778", "longitude": "108.2208"},
        files={"photo": ("s.jpg", _fake_selfie(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    record_id = checkin.json()["data"]["id"]
    hr_token, hr_id = await _login_as(client, db_session, "hr_review@company.com", role="HR")

    response = await client.patch(
        f"/api/attendance/{record_id}/review",
        json={"review_status": "approved"},
        headers={"Authorization": f"Bearer {hr_token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["review_status"] == "approved"

    log = (await db_session.execute(
        text("SELECT new_values FROM audit_logs WHERE record_id = :id ORDER BY changed_at DESC LIMIT 1"),
        {"id": record_id},
    )).one()
    assert log.new_values["review_status"] == "approved"


@pytest.mark.asyncio
async def test_employee_cannot_review(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session)
    office_id = await _insert_office(db_session)
    emp_id, email = await _insert_remote_employee(db_session, shift_id, office_id)
    token = await _login_remote_employee(client, email)

    response = await client.patch(
        f"/api/attendance/{emp_id}/review",
        json={"review_status": "approved"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_review_rejects_invalid_status_value(client, db_session):
    hr_token, _ = await _login_as(client, db_session, "hr_bad@company.com", role="HR")

    response = await client.patch(
        f"/api/attendance/{uuid.uuid4()}/review",
        json={"review_status": "maybe"},
        headers={"Authorization": f"Bearer {hr_token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_STATUS"


@pytest.mark.asyncio
async def test_daily_attendance_shows_on_leave_instead_of_absent(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session, working_days="{1,2,3,4,5,6,7}")
    token, emp_id = await _login_as(client, db_session, "on-leave-daily@company.com", role="EMPLOYEE")
    await db_session.execute(
        text("UPDATE employees SET shift_id = :shift WHERE id = :id"), {"shift": shift_id, "id": emp_id}
    )
    await db_session.commit()

    leave_type_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO leave_types (id, name, color, requires_allocation) VALUES (:id, 'Nghỉ ốm', '#DC2626', false)"),
        {"id": leave_type_id},
    )
    target_date = date(2026, 8, 10)
    await db_session.execute(
        text(
            "INSERT INTO leave_requests (employee_id, leave_type_id, date_from, date_to, days_count, status, created_by) "
            "VALUES (:emp, :type, :d, :d, 1, 'approved', :emp)"
        ),
        {"emp": emp_id, "type": leave_type_id, "d": target_date},
    )
    await db_session.commit()

    response = await client.get(
        f"/api/attendance/daily?date={target_date.isoformat()}",
        headers={"Authorization": f"Bearer {token}"},
    )

    row = next(r for r in response.json()["data"] if r["employee"]["id"] == emp_id)
    assert row["status"] == "on_leave"


@pytest.mark.asyncio
async def test_daily_attendance_shows_holiday_instead_of_absent(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session, working_days="{1,2,3,4,5,6,7}")
    token, emp_id = await _login_as(client, db_session, "holiday-daily@company.com", role="EMPLOYEE")
    await db_session.execute(
        text("UPDATE employees SET shift_id = :shift WHERE id = :id"), {"shift": shift_id, "id": emp_id}
    )
    await db_session.commit()

    target_date = date(2026, 9, 2)
    await db_session.execute(
        text("INSERT INTO holidays (name, date_from, date_to) VALUES ('Quốc khánh', :d, :d)"), {"d": target_date}
    )
    await db_session.commit()

    response = await client.get(
        f"/api/attendance/daily?date={target_date.isoformat()}",
        headers={"Authorization": f"Bearer {token}"},
    )

    row = next(r for r in response.json()["data"] if r["employee"]["id"] == emp_id)
    assert row["status"] == "holiday"


@pytest.mark.asyncio
async def test_daily_attendance_holiday_wins_over_leave_on_same_date(client, db_session):
    await _insert_company(db_session)
    shift_id = await _insert_shift(db_session, working_days="{1,2,3,4,5,6,7}")
    token, emp_id = await _login_as(client, db_session, "holiday-beats-leave@company.com", role="EMPLOYEE")
    await db_session.execute(
        text("UPDATE employees SET shift_id = :shift WHERE id = :id"), {"shift": shift_id, "id": emp_id}
    )
    await db_session.commit()

    leave_type_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO leave_types (id, name, color, requires_allocation) VALUES (:id, 'Nghỉ ốm', '#DC2626', false)"),
        {"id": leave_type_id},
    )
    target_date = date(2026, 9, 2)
    await db_session.execute(
        text(
            "INSERT INTO leave_requests (employee_id, leave_type_id, date_from, date_to, days_count, status, created_by) "
            "VALUES (:emp, :type, :d, :d, 1, 'approved', :emp)"
        ),
        {"emp": emp_id, "type": leave_type_id, "d": target_date},
    )
    await db_session.execute(
        text("INSERT INTO holidays (name, date_from, date_to) VALUES ('Quốc khánh', :d, :d)"), {"d": target_date}
    )
    await db_session.commit()

    response = await client.get(
        f"/api/attendance/daily?date={target_date.isoformat()}",
        headers={"Authorization": f"Bearer {token}"},
    )

    row = next(r for r in response.json()["data"] if r["employee"]["id"] == emp_id)
    assert row["status"] == "holiday"

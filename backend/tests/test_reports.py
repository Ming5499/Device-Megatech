import uuid
from datetime import date, datetime, timedelta, timezone
from io import BytesIO

import pytest
from openpyxl import load_workbook
from sqlalchemy import text

from app.core.security import hash_password
from app.services import report_service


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


async def _insert_department(db_session, name="IT"):
    dept_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO departments (id, name, is_active) VALUES (:id, :name, true)"),
        {"id": dept_id, "name": name},
    )
    await db_session.commit()
    return dept_id


async def _insert_shift(db_session, working_days="{1,2,3,4,5}", start="08:30", end="17:30", tolerance=10, is_overnight=False):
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


async def _insert_employee(db_session, shift_id, department_id=None, full_name="Test Employee", email=None):
    emp_id = str(uuid.uuid4())
    email = email or f"{uuid.uuid4().hex[:8]}@company.com"
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, department_id, allow_remote, is_active) "
            "VALUES (:id, :name, :email, 'x', 'EMPLOYEE', :shift_id, :dept_id, false, true)"
        ),
        {"id": emp_id, "name": full_name, "email": email, "shift_id": shift_id, "dept_id": department_id},
    )
    await db_session.commit()
    return emp_id


async def _insert_record(db_session, emp_id, shift_id, record_date, status, check_in=None, check_out=None):
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (id, employee_id, shift_id, date, check_in_time, check_out_time, status, type) "
            "VALUES (:id, :emp, :shift, :date, :cin, :cout, :status, 'onsite')"
        ),
        {"id": str(uuid.uuid4()), "emp": emp_id, "shift": shift_id, "date": record_date,
         "cin": check_in, "cout": check_out, "status": status},
    )
    await db_session.commit()


def test_resolve_period_requires_exactly_one_pair():
    from app.api.errors import AppError

    with pytest.raises(AppError) as exc:
        report_service.resolve_period(None, None, None, None)
    assert exc.value.code == "INVALID_PERIOD"

    with pytest.raises(AppError) as exc:
        report_service.resolve_period(7, 2026, date(2026, 7, 1), date(2026, 7, 31))
    assert exc.value.code == "INVALID_PERIOD"


def test_resolve_period_month_year_resolves_to_month_bounds():
    start, end = report_service.resolve_period(7, 2026, None, None)
    assert start == date(2026, 7, 1)
    assert end == date(2026, 7, 31)


def test_resolve_period_rejects_start_after_end():
    from app.api.errors import AppError

    with pytest.raises(AppError) as exc:
        report_service.resolve_period(None, None, date(2026, 7, 10), date(2026, 7, 1))
    assert exc.value.code == "INVALID_PERIOD"


@pytest.mark.asyncio
async def test_monthly_report_counts_statuses_correctly(db_session):
    dept_id = await _insert_department(db_session, "IT")
    shift_id = await _insert_shift(db_session, working_days="{1,2,3,4,5,6,7}")
    emp_id = await _insert_employee(db_session, shift_id, department_id=dept_id, full_name="Nguyen Van A")

    now = datetime.now(timezone.utc)
    later = now + timedelta(hours=8)
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 1), "on_time", check_in=now, check_out=later)
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 2), "late", check_in=now, check_out=later)
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 3), "absent")
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 4), "incomplete", check_in=now)

    result = await report_service.get_monthly_report(db_session, date(2026, 7, 1), date(2026, 7, 31))
    row = next(r for r in result["records"] if r["employee"]["id"] == emp_id)
    assert row["on_time"] == 1
    assert row["late"] == 1
    assert row["absent"] == 1
    assert row["incomplete"] == 1
    assert row["department"] == "IT"


@pytest.mark.asyncio
async def test_monthly_report_total_working_days_matches_shift_working_days(db_session):
    shift_id = await _insert_shift(db_session, working_days="{1,2,3,4,5}")  # Mon-Fri
    emp_id = await _insert_employee(db_session, shift_id)

    # 2026-07-20 (Mon) .. 2026-07-26 (Sun): 5 weekdays
    result = await report_service.get_monthly_report(db_session, date(2026, 7, 20), date(2026, 7, 26))
    row = next(r for r in result["records"] if r["employee"]["id"] == emp_id)
    assert row["total_working_days"] == 5


@pytest.mark.asyncio
async def test_monthly_report_filters_by_department_and_employee(db_session):
    dept_a = await _insert_department(db_session, "Dept A")
    dept_b = await _insert_department(db_session, "Dept B")
    shift_id = await _insert_shift(db_session)
    emp_a = await _insert_employee(db_session, shift_id, department_id=dept_a, full_name="Emp A")
    emp_b = await _insert_employee(db_session, shift_id, department_id=dept_b, full_name="Emp B")

    by_dept = await report_service.get_monthly_report(db_session, date(2026, 7, 1), date(2026, 7, 31), dept_id=dept_a)
    ids = {r["employee"]["id"] for r in by_dept["records"]}
    assert ids == {emp_a}

    by_emp = await report_service.get_monthly_report(db_session, date(2026, 7, 1), date(2026, 7, 31), emp_id=emp_b)
    ids = {r["employee"]["id"] for r in by_emp["records"]}
    assert ids == {emp_b}


@pytest.mark.asyncio
async def test_monthly_route_requires_director_or_hr_role(client, db_session):
    token, _ = await _login_as(client, db_session, "emp-reports1@company.com", role="EMPLOYEE")
    resp = await client.get(
        "/api/reports/monthly", params={"month": 7, "year": 2026},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_monthly_route_is_cached_for_300_seconds(client, db_session):
    token, _ = await _login_as(client, db_session, "director-reports1@company.com")
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="Cached Emp")

    resp1 = await client.get(
        "/api/reports/monthly", params={"month": 7, "year": 2026},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp1.status_code == 200
    row = next(r for r in resp1.json()["data"]["records"] if r["employee"]["id"] == emp_id)
    assert row["on_time"] == 0

    now = datetime.now(timezone.utc)
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 15), "on_time", check_in=now, check_out=now + timedelta(hours=8))

    resp2 = await client.get(
        "/api/reports/monthly", params={"month": 7, "year": 2026},
        headers={"Authorization": f"Bearer {token}"},
    )
    row2 = next(r for r in resp2.json()["data"]["records"] if r["employee"]["id"] == emp_id)
    assert row2["on_time"] == 0  # still cached, doesn't see the new record yet


@pytest.mark.asyncio
async def test_overtime_report_caps_at_standard_shift_hours_on_working_day(db_session):
    shift_id = await _insert_shift(db_session, working_days="{1,2,3,4,5}", start="08:30", end="17:30")  # 9h standard
    emp_id = await _insert_employee(db_session, shift_id, full_name="OT Emp")

    # 2026-07-20 is a Monday (working day) -- worked 08:00-19:00 = 11h, standard 9h -> 2h OT
    check_in = datetime(2026, 7, 20, 1, 0, tzinfo=timezone.utc)   # 08:00 VN
    check_out = datetime(2026, 7, 20, 12, 0, tzinfo=timezone.utc)  # 19:00 VN
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 20), "late", check_in=check_in, check_out=check_out)

    result = await report_service.get_overtime_report(db_session, date(2026, 7, 20), date(2026, 7, 20))
    row = next(r for r in result["records"] if r["employee"]["id"] == emp_id)
    assert row["days"] == 1
    assert row["hours"] == pytest.approx(2.0)


@pytest.mark.asyncio
async def test_overtime_report_counts_full_duration_on_day_off(db_session):
    shift_id = await _insert_shift(db_session, working_days="{1,2,3,4,5}", start="08:30", end="17:30")
    emp_id = await _insert_employee(db_session, shift_id, full_name="OT Weekend Emp")

    # 2026-07-25 is a Saturday -- not in working_days -- entire duration is OT
    check_in = datetime(2026, 7, 25, 1, 0, tzinfo=timezone.utc)   # 08:00 VN
    check_out = datetime(2026, 7, 25, 5, 0, tzinfo=timezone.utc)  # 12:00 VN
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 25), "on_time", check_in=check_in, check_out=check_out)

    result = await report_service.get_overtime_report(db_session, date(2026, 7, 25), date(2026, 7, 25))
    row = next(r for r in result["records"] if r["employee"]["id"] == emp_id)
    assert row["days"] == 1
    assert row["hours"] == pytest.approx(4.0)


@pytest.mark.asyncio
async def test_overtime_report_ignores_incomplete_and_absent_records(db_session):
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id, full_name="No OT Emp")

    now = datetime.now(timezone.utc)
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 20), "absent")
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 21), "incomplete", check_in=now)

    result = await report_service.get_overtime_report(db_session, date(2026, 7, 20), date(2026, 7, 21))
    row = next(r for r in result["records"] if r["employee"]["id"] == emp_id)
    assert row["days"] == 0
    assert row["hours"] == 0


@pytest.mark.asyncio
async def test_overtime_route_requires_director_or_hr_role(client, db_session):
    token, _ = await _login_as(client, db_session, "emp-reports2@company.com", role="EMPLOYEE")
    resp = await client.get(
        "/api/reports/overtime", params={"month": 7, "year": 2026},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


def test_build_monthly_report_xlsx_writes_header_and_rows():
    report = {
        "period": "01/07/2026 - 31/07/2026",
        "records": [
            {"employee": {"id": "e1", "full_name": "Nguyen Van A"}, "department": "IT", "shift": "Ca sáng",
             "on_time": 20, "late": 1, "absent": 0, "incomplete": 1, "total_working_days": 22},
        ],
    }
    from app.services.report_export_service import build_monthly_report_xlsx

    buffer = build_monthly_report_xlsx(report)
    wb = load_workbook(buffer)
    ws = wb.active
    header = [c.value for c in ws[1]]
    assert header == ["Họ tên", "Phòng ban", "Ca", "Đúng giờ", "Muộn", "Vắng", "Chưa hoàn tất", "Tổng công"]
    row = [c.value for c in ws[2]]
    assert row == ["Nguyen Van A", "IT", "Ca sáng", 20, 1, 0, 1, 22]


@pytest.mark.asyncio
async def test_export_route_returns_xlsx_with_correct_headers(client, db_session):
    token, _ = await _login_as(client, db_session, "director-reports2@company.com")
    shift_id = await _insert_shift(db_session)
    await _insert_employee(db_session, shift_id, full_name="Export Emp")

    resp = await client.get(
        "/api/reports/monthly/export", params={"month": 7, "year": 2026},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert 'attachment; filename="cham_cong_2026-07-01_2026-07-31.xlsx"' == resp.headers["content-disposition"]

    wb = load_workbook(BytesIO(resp.content))
    ws = wb.active
    values = [c.value for c in ws[2]]
    assert values[0] == "Export Emp"


@pytest.mark.asyncio
async def test_export_route_requires_director_or_hr_role(client, db_session):
    token, _ = await _login_as(client, db_session, "emp-reports3@company.com", role="EMPLOYEE")
    resp = await client.get(
        "/api/reports/monthly/export", params={"month": 7, "year": 2026},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_trend_returns_months_oldest_to_newest_with_correct_totals(db_session):
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id)

    await _insert_record(
        db_session, emp_id, shift_id, date(2026, 6, 5), "on_time",
        check_in=datetime(2026, 6, 5, 1, 0, tzinfo=timezone.utc), check_out=datetime(2026, 6, 5, 10, 0, tzinfo=timezone.utc),
    )
    await _insert_record(
        db_session, emp_id, shift_id, date(2026, 6, 12), "late",
        check_in=datetime(2026, 6, 12, 2, 0, tzinfo=timezone.utc), check_out=datetime(2026, 6, 12, 10, 0, tzinfo=timezone.utc),
    )
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 3), "absent")

    result = await report_service.get_report_trend(db_session, months=2, dept_id=None, emp_id=None, today=date(2026, 7, 15))

    assert [m["label"] for m in result["months"]] == ["06/2026", "07/2026"]
    june, july = result["months"]
    assert june["on_time"] == 1
    assert june["late"] == 1
    assert june["absent"] == 0
    assert july["absent"] == 1
    assert july["on_time"] == 0


@pytest.mark.asyncio
async def test_trend_applies_department_filter(db_session):
    dept_a = await _insert_department(db_session, "Sales")
    dept_b = await _insert_department(db_session, "IT")
    shift_id = await _insert_shift(db_session)
    emp_a = await _insert_employee(db_session, shift_id, department_id=dept_a)
    emp_b = await _insert_employee(db_session, shift_id, department_id=dept_b)

    await _insert_record(
        db_session, emp_a, shift_id, date(2026, 7, 5), "on_time",
        check_in=datetime(2026, 7, 5, 1, 0, tzinfo=timezone.utc), check_out=datetime(2026, 7, 5, 10, 0, tzinfo=timezone.utc),
    )
    await _insert_record(
        db_session, emp_b, shift_id, date(2026, 7, 6), "on_time",
        check_in=datetime(2026, 7, 6, 1, 0, tzinfo=timezone.utc), check_out=datetime(2026, 7, 6, 10, 0, tzinfo=timezone.utc),
    )

    result = await report_service.get_report_trend(db_session, months=1, dept_id=dept_a, emp_id=None, today=date(2026, 7, 15))

    assert result["months"][0]["on_time"] == 1


@pytest.mark.asyncio
async def test_trend_returns_zeros_for_month_with_no_data(db_session):
    shift_id = await _insert_shift(db_session)
    await _insert_employee(db_session, shift_id)

    result = await report_service.get_report_trend(db_session, months=1, dept_id=None, emp_id=None, today=date(2026, 3, 15))

    month = result["months"][0]
    assert month["label"] == "03/2026"
    assert month["on_time"] == 0
    assert month["late"] == 0
    assert month["absent"] == 0
    assert month["incomplete"] == 0
    assert month["overtime_hours"] == 0


@pytest.mark.asyncio
async def test_trend_employee_role_forbidden(client, db_session):
    token, _ = await _login_as(client, db_session, "emp-trend@company.com", role="EMPLOYEE")

    response = await client.get("/api/reports/trend", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_trend_spans_year_boundary_in_correct_order(db_session):
    # Task 1 review finding (2026-07-24): the brief's own test list never
    # exercised the `while m < 1: m += 12; y -= 1` rollover branch -- verified
    # correct by manual trace during review, but that's not a regression net.
    # today=2026-01-15, months=3 must yield Nov 2025, Dec 2025, Jan 2026 in
    # that order.
    shift_id = await _insert_shift(db_session)
    emp_id = await _insert_employee(db_session, shift_id)

    await _insert_record(
        db_session, emp_id, shift_id, date(2025, 11, 10), "on_time",
        check_in=datetime(2025, 11, 10, 1, 0, tzinfo=timezone.utc), check_out=datetime(2025, 11, 10, 10, 0, tzinfo=timezone.utc),
    )
    await _insert_record(db_session, emp_id, shift_id, date(2025, 12, 15), "absent")
    await _insert_record(
        db_session, emp_id, shift_id, date(2026, 1, 8), "late",
        check_in=datetime(2026, 1, 8, 2, 0, tzinfo=timezone.utc), check_out=datetime(2026, 1, 8, 10, 0, tzinfo=timezone.utc),
    )

    result = await report_service.get_report_trend(db_session, months=3, dept_id=None, emp_id=None, today=date(2026, 1, 15))

    assert [m["label"] for m in result["months"]] == ["11/2025", "12/2025", "01/2026"]
    nov, dec, jan = result["months"]
    assert nov["on_time"] == 1
    assert dec["absent"] == 1
    assert jan["late"] == 1

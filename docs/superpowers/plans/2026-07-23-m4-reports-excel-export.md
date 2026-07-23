# M4 — Reports + Excel Export Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Báo cáo (Reports) page — monthly attendance summary, department breakdown, overtime, and Excel export — for DIRECTOR/HR, per `docs/superpowers/specs/2026-07-23-m4-reports-excel-export-design.md`.

**Architecture:** Backend follows the query-then-aggregate-in-Python pattern already established in `dashboard_service.py`/`attendance_service._attendance_rows_for_date` — no raw-SQL aggregation, no new ERD tables/columns. Frontend follows the existing admin-console page patterns (`Calendar.jsx`'s period picker, `Organization.jsx`'s `PillTabs`, shared `Table`/`Select`/`Input` primitives).

**Tech Stack:** FastAPI async + SQLAlchemy 2.0 async (backend, unchanged), `openpyxl` (new — Excel generation), React 18 + Vite + Tailwind (frontend, unchanged), no new frontend dependencies (file download via native Blob/`<a download>`, no library).

## Global Constraints

- Auth on all 3 new endpoints (`GET /api/reports/monthly`, `GET /api/reports/overtime`, `GET /api/reports/monthly/export`): `Depends(require_role("DIRECTOR", "HR"))` — matches `docs/API_Doc_Fuwa_AMS_v1.0.md` §7.
- Employee scope for every report: `Employee.is_active == True` AND `Employee.shift_id.is_not(None)` — same convention as Dashboard/AttendanceDaily/Calendar. No historical/deactivated-employee reporting in this sub-project.
- Period resolution: exactly one of `(month, year)` or `(start_date, end_date)` — enforced by a single shared `resolve_period(...)` helper, invalid combos raise `AppError(400, "INVALID_PERIOD", ...)`.
- `GET /api/reports/monthly` is Redis-cached 300s, cache key MUST include every filter param (`start_date`, `end_date`, `dept_id`, `emp_id`) — unlike `dashboard_service`'s parameterless cache. `GET /api/reports/overtime` and `GET /api/reports/monthly/export` are NOT cached (P2 / explicit user-triggered download, not a polling path).
- No new ERD tables or columns — every value is computed from `attendance_records`/`employees`/`departments`/`shifts` as they exist today.
- Overtime formula (gap, no PRD/API_Doc/ERD spec — decided during brainstorm, log to `docs/decisions.md` in Task 2): for each `attendance_record` in the period with both `check_in_time` and `check_out_time` set, using the record's own snapshotted `shift_id` (not the employee's current shift) — if the record's `date.isoweekday()` is in that shift's `working_days`: `OT_hours = max(0, worked_hours - standard_shift_hours)`; if NOT in `working_days` (worked on a day off): `OT_hours = worked_hours` (entire duration). `standard_shift_hours` = `end_time - start_time`, +24h if `is_overnight` and `end <= start`.
- `GET /api/reports/overtime` itself is a new endpoint not in the original API_Doc (RPT-05 is P2, undocumented) — log this alongside the formula gap in Task 2's `docs/decisions.md` entry.

---

### Task 1: Backend — `resolve_period` + monthly summary report + `GET /api/reports/monthly`

**Files:**
- Create: `backend/app/services/report_service.py`
- Create: `backend/app/api/reports.py`
- Modify: `backend/app/main.py` — register `reports_router`
- Test: `backend/tests/test_reports.py`

**Interfaces:**
- Produces: `report_service.resolve_period(month: int|None, year: int|None, start_date: date|None, end_date: date|None) -> tuple[date, date]` (raises `AppError(400, "INVALID_PERIOD", ...)` on invalid combos); `report_service._scoped_employees(db, dept_id: str|None, emp_id: str|None) -> list[Employee]` (private, reused by Task 2); `report_service._period_label(start_date, end_date) -> str` (private, reused by Task 2); `report_service.get_monthly_report(db, start_date, end_date, dept_id=None, emp_id=None) -> dict` (uncached, reused directly by Task 3's export); `report_service.get_monthly_report_cached(db, start_date, end_date, dept_id, emp_id) -> dict` (300s Redis cache wrapper, used only by the JSON route); router `reports_router` at `backend/app/api/reports.py` with `GET /api/reports/monthly`.
- Consumes: nothing from other new-in-this-plan tasks (first task).

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_reports.py`:

```python
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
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
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 1), "on_time", check_in=now, check_out=now)
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 2), "late", check_in=now, check_out=now)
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
    await _insert_record(db_session, emp_id, shift_id, date(2026, 7, 15), "on_time", check_in=now, check_out=now)

    resp2 = await client.get(
        "/api/reports/monthly", params={"month": 7, "year": 2026},
        headers={"Authorization": f"Bearer {token}"},
    )
    row2 = next(r for r in resp2.json()["data"]["records"] if r["employee"]["id"] == emp_id)
    assert row2["on_time"] == 0  # still cached, doesn't see the new record yet
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_reports.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.report_service'` (and route 404s).

- [ ] **Step 3: Implement `report_service.py`**

Create `backend/app/services/report_service.py`:

```python
import calendar
import json
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.redis_client import get_redis
from app.models.attendance_record import AttendanceRecord
from app.models.department import Department
from app.models.employee import Employee
from app.models.shift import Shift

CACHE_TTL_SECONDS = 300


def resolve_period(
    month: int | None, year: int | None, start_date: date | None, end_date: date | None
) -> tuple[date, date]:
    has_month_year = month is not None and year is not None
    has_range = start_date is not None and end_date is not None
    if has_month_year == has_range:
        raise AppError(400, "INVALID_PERIOD", "Phải truyền đúng 1 trong 2: (month, year) hoặc (start_date, end_date)")

    if has_month_year:
        last_day = calendar.monthrange(year, month)[1]
        start_date = date(year, month, 1)
        end_date = date(year, month, last_day)

    if start_date > end_date:
        raise AppError(400, "INVALID_PERIOD", "start_date phải nhỏ hơn hoặc bằng end_date")

    return start_date, end_date


def _period_label(start_date: date, end_date: date) -> str:
    return f"{start_date.strftime('%d/%m/%Y')} - {end_date.strftime('%d/%m/%Y')}"


async def _scoped_employees(db: AsyncSession, dept_id: str | None, emp_id: str | None) -> list[Employee]:
    stmt = select(Employee).where(Employee.is_active == True, Employee.shift_id.is_not(None))  # noqa: E712
    if dept_id is not None:
        stmt = stmt.where(Employee.department_id == dept_id)
    if emp_id is not None:
        stmt = stmt.where(Employee.id == emp_id)
    return (await db.execute(stmt)).scalars().all()


async def get_monthly_report(
    db: AsyncSession, start_date: date, end_date: date, dept_id: str | None = None, emp_id: str | None = None
) -> dict:
    employees = await _scoped_employees(db, dept_id, emp_id)
    if not employees:
        return {"period": _period_label(start_date, end_date), "records": []}

    dept_ids = {e.department_id for e in employees if e.department_id is not None}
    departments = (
        (await db.execute(select(Department).where(Department.id.in_(dept_ids)))).scalars().all() if dept_ids else []
    )
    dept_by_id = {d.id: d for d in departments}

    shift_ids = {e.shift_id for e in employees}
    shifts = (await db.execute(select(Shift).where(Shift.id.in_(shift_ids)))).scalars().all() if shift_ids else []
    shift_by_id = {s.id: s for s in shifts}

    emp_ids = [e.id for e in employees]
    records = (
        await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.employee_id.in_(emp_ids),
                AttendanceRecord.date >= start_date,
                AttendanceRecord.date <= end_date,
            )
        )
    ).scalars().all()
    records_by_emp: dict = {}
    for r in records:
        records_by_emp.setdefault(r.employee_id, []).append(r)

    period_days = [start_date + timedelta(days=i) for i in range((end_date - start_date).days + 1)]

    result_records = []
    for emp in employees:
        dept = dept_by_id.get(emp.department_id) if emp.department_id else None
        shift = shift_by_id.get(emp.shift_id)
        counts = {"on_time": 0, "late": 0, "absent": 0, "incomplete": 0}
        for r in records_by_emp.get(emp.id, []):
            if r.status in counts:
                counts[r.status] += 1
        total_working_days = sum(1 for d in period_days if shift and d.isoweekday() in shift.working_days)
        result_records.append(
            {
                "employee": {"id": str(emp.id), "full_name": emp.full_name},
                "department": dept.name if dept else None,
                "shift": shift.name if shift else None,
                "on_time": counts["on_time"],
                "late": counts["late"],
                "absent": counts["absent"],
                "incomplete": counts["incomplete"],
                "total_working_days": total_working_days,
            }
        )
    return {"period": _period_label(start_date, end_date), "records": result_records}


async def get_monthly_report_cached(
    db: AsyncSession, start_date: date, end_date: date, dept_id: str | None, emp_id: str | None
) -> dict:
    redis = get_redis()
    key = f"reports:monthly:{start_date.isoformat()}:{end_date.isoformat()}:{dept_id or 'all'}:{emp_id or 'all'}"
    cached = await redis.get(key)
    if cached is not None:
        return json.loads(cached)

    result = await get_monthly_report(db, start_date, end_date, dept_id, emp_id)
    await redis.set(key, json.dumps(result), ex=CACHE_TTL_SECONDS)
    return result
```

- [ ] **Step 4: Implement the route**

Create `backend/app/api/reports.py`:

```python
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.services import report_service

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/monthly")
async def get_monthly(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    dept_id: str | None = None,
    emp_id: str | None = None,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    resolved_start, resolved_end = report_service.resolve_period(month, year, start_date, end_date)
    result = await report_service.get_monthly_report_cached(db, resolved_start, resolved_end, dept_id, emp_id)
    return success_response(result)
```

Modify `backend/app/main.py` — add import and include:

```python
from app.api.reports import router as reports_router
```

(add alongside the other router imports), and:

```python
app.include_router(reports_router)
```

(add alongside the other `app.include_router(...)` calls).

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_reports.py -v`
Expected: PASS (all 7 tests)

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/report_service.py backend/app/api/reports.py backend/app/main.py backend/tests/test_reports.py
git commit -m "feat: add GET /api/reports/monthly (period summary, cached 300s)"
```

---

### Task 2: Backend — Overtime report + `GET /api/reports/overtime`

**Files:**
- Modify: `backend/app/services/report_service.py` — add `get_overtime_report`
- Modify: `backend/app/api/reports.py` — add `GET /overtime` route
- Modify: `docs/decisions.md` — log the OT-formula + new-endpoint gap (append-only, do not edit existing entries)
- Test: `backend/tests/test_reports.py` (append)

**Interfaces:**
- Consumes: `report_service.resolve_period`, `report_service._scoped_employees`, `report_service._period_label` (Task 1).
- Produces: `report_service.get_overtime_report(db, start_date, end_date, dept_id=None, emp_id=None) -> dict`; route `GET /api/reports/overtime`.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_reports.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_reports.py -v -k overtime`
Expected: FAIL — `AttributeError: module 'app.services.report_service' has no attribute 'get_overtime_report'` (and route 404).

- [ ] **Step 3: Implement `get_overtime_report`**

Append to `backend/app/services/report_service.py` (change the existing `from datetime import date, timedelta` import line to `from datetime import date, datetime, timedelta` — `datetime.combine` is needed by `_shift_standard_hours` below):

```python
def _shift_standard_hours(shift: Shift) -> float:
    start = datetime.combine(date(2000, 1, 1), shift.start_time)
    end = datetime.combine(date(2000, 1, 1), shift.end_time)
    if end <= start:
        end += timedelta(days=1)
    return (end - start).total_seconds() / 3600


async def get_overtime_report(
    db: AsyncSession, start_date: date, end_date: date, dept_id: str | None = None, emp_id: str | None = None
) -> dict:
    employees = await _scoped_employees(db, dept_id, emp_id)
    if not employees:
        return {"period": _period_label(start_date, end_date), "records": []}

    dept_ids = {e.department_id for e in employees if e.department_id is not None}
    departments = (
        (await db.execute(select(Department).where(Department.id.in_(dept_ids)))).scalars().all() if dept_ids else []
    )
    dept_by_id = {d.id: d for d in departments}

    emp_by_id = {e.id: e for e in employees}
    emp_ids = list(emp_by_id.keys())
    records = (
        await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.employee_id.in_(emp_ids),
                AttendanceRecord.date >= start_date,
                AttendanceRecord.date <= end_date,
                AttendanceRecord.check_in_time.is_not(None),
                AttendanceRecord.check_out_time.is_not(None),
            )
        )
    ).scalars().all()

    record_shift_ids = {r.shift_id for r in records}
    shifts = (
        (await db.execute(select(Shift).where(Shift.id.in_(record_shift_ids)))).scalars().all()
        if record_shift_ids else []
    )
    shift_by_id = {s.id: s for s in shifts}

    # Also resolve each employee's *current* shift for display (an employee with zero
    # qualifying OT records still gets a 0/0 row, using their current shift's name).
    current_shift_ids = {e.shift_id for e in employees}
    current_shifts = (
        (await db.execute(select(Shift).where(Shift.id.in_(current_shift_ids)))).scalars().all()
        if current_shift_ids else []
    )
    current_shift_by_id = {s.id: s for s in current_shifts}

    days_by_emp: dict = {}
    hours_by_emp: dict = {}
    for r in records:
        shift = shift_by_id.get(r.shift_id)
        if shift is None:
            continue
        worked_hours = (r.check_out_time - r.check_in_time).total_seconds() / 3600
        if r.date.isoweekday() in shift.working_days:
            ot_hours = max(0.0, worked_hours - _shift_standard_hours(shift))
        else:
            ot_hours = worked_hours
        if ot_hours > 0:
            days_by_emp[r.employee_id] = days_by_emp.get(r.employee_id, 0) + 1
            hours_by_emp[r.employee_id] = hours_by_emp.get(r.employee_id, 0.0) + ot_hours

    result_records = []
    for emp in employees:
        dept = dept_by_id.get(emp.department_id) if emp.department_id else None
        shift = current_shift_by_id.get(emp.shift_id)
        result_records.append(
            {
                "employee": {"id": str(emp.id), "full_name": emp.full_name},
                "department": dept.name if dept else None,
                "shift": shift.name if shift else None,
                "days": days_by_emp.get(emp.id, 0),
                "hours": round(hours_by_emp.get(emp.id, 0.0), 2),
            }
        )
    return {"period": _period_label(start_date, end_date), "records": result_records}
```

- [ ] **Step 4: Add the route**

Append to `backend/app/api/reports.py`:

```python
@router.get("/overtime")
async def get_overtime(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    dept_id: str | None = None,
    emp_id: str | None = None,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    resolved_start, resolved_end = report_service.resolve_period(month, year, start_date, end_date)
    result = await report_service.get_overtime_report(db, resolved_start, resolved_end, dept_id, emp_id)
    return success_response(result)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_reports.py -v`
Expected: PASS (all 11 tests so far)

- [ ] **Step 6: Log the gap to `docs/decisions.md`**

Append one entry (do not edit any existing line), dated `[2026-07-23]`, tagged `[reports]`, in the same style as existing entries: RPT-05 has no OT formula in PRD/API_Doc/ERD and no dedicated endpoint in API_Doc (P2, undocumented) — decision: implemented per the design spec's brainstormed formula (`OT = max(0, worked − standard)` on working days, full duration on days off, only for records with both check-in and check-out), and added a new endpoint `GET /api/reports/overtime` (not in the original API_Doc) since the design handoff's Overtime tab was chosen to be built in this sub-project rather than deferred.

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/report_service.py backend/app/api/reports.py backend/tests/test_reports.py docs/decisions.md
git commit -m "feat: add GET /api/reports/overtime (RPT-05, new endpoint + gap decision)"
```

---

### Task 3: Backend — Excel export (`GET /api/reports/monthly/export`)

**Files:**
- Create: `backend/app/services/report_export_service.py`
- Modify: `backend/app/api/reports.py` — add `GET /monthly/export` route
- Modify: `backend/requirements.txt` — add `openpyxl==3.1.2`
- Modify: `docs/decisions.md` — log the `emp_id` param gap (append-only)
- Test: `backend/tests/test_reports.py` (append)

**Interfaces:**
- Consumes: `report_service.resolve_period`, `report_service.get_monthly_report` (Task 1, uncached — export must always reflect live data).
- Produces: `report_export_service.build_monthly_report_xlsx(report: dict) -> BytesIO`; route `GET /api/reports/monthly/export`.

**Gap found while wiring this task:** `docs/API_Doc_Fuwa_AMS_v1.0.md` §7.2's param table for `/monthly/export` omits `emp_id` (only `month`/`year`/`start_date`/`end_date`/`dept_id` are listed), unlike §7.1's `/monthly` which has it. No stated reason for the asymmetry. **Decision:** include `emp_id` on export too, for consistency with the sibling JSON endpoint (an HR user filtering the JSON view to one employee should be able to export exactly that view) — log this in Step 6 below, same pattern as prior "brief silently narrows the API doc" gaps in `docs/decisions.md` (2026-07-20, `[planning, M2]`).

- [ ] **Step 1: Add `openpyxl` to requirements**

Modify `backend/requirements.txt` — add a new line:

```
openpyxl==3.1.2
```

Install: `cd backend && .venv312/Scripts/pip.exe install openpyxl==3.1.2`

- [ ] **Step 2: Write the failing tests**

Append to `backend/tests/test_reports.py` (add `from io import BytesIO` and `from openpyxl import load_workbook` to the top imports):

```python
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
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_reports.py -v -k "xlsx or export"`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.report_export_service'` (and route 404).

- [ ] **Step 4: Implement `report_export_service.py`**

Create `backend/app/services/report_export_service.py`:

```python
from io import BytesIO

from openpyxl import Workbook

_COLUMNS = [
    ("Họ tên", lambda r: r["employee"]["full_name"]),
    ("Phòng ban", lambda r: r["department"]),
    ("Ca", lambda r: r["shift"]),
    ("Đúng giờ", lambda r: r["on_time"]),
    ("Muộn", lambda r: r["late"]),
    ("Vắng", lambda r: r["absent"]),
    ("Chưa hoàn tất", lambda r: r["incomplete"]),
    ("Tổng công", lambda r: r["total_working_days"]),
]


def build_monthly_report_xlsx(report: dict) -> BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "Báo cáo chấm công"
    ws.append([label for label, _ in _COLUMNS])
    for record in report["records"]:
        ws.append([getter(record) for _, getter in _COLUMNS])

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer
```

- [ ] **Step 5: Add the route**

Modify `backend/app/api/reports.py` — add to the imports:

```python
from fastapi.responses import StreamingResponse

from app.services import report_export_service
```

Append the route:

```python
@router.get("/monthly/export")
async def export_monthly(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    dept_id: str | None = None,
    emp_id: str | None = None,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    resolved_start, resolved_end = report_service.resolve_period(month, year, start_date, end_date)
    result = await report_service.get_monthly_report(db, resolved_start, resolved_end, dept_id, emp_id)
    buffer = report_export_service.build_monthly_report_xlsx(result)
    filename = f"cham_cong_{resolved_start.isoformat()}_{resolved_end.isoformat()}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
```

- [ ] **Step 6: Log the `emp_id` gap to `docs/decisions.md`**

Append one entry (do not edit any existing line), dated `[2026-07-23]`, tagged `[reports]`: `docs/API_Doc_Fuwa_AMS_v1.0.md` §7.2's export param table omits `emp_id` (present on the sibling §7.1 JSON endpoint) with no stated reason — decision: added `emp_id` to the export endpoint too, for consistency (an HR user filtering the JSON report to one employee should be able to export that same filtered view).

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_reports.py -v`
Expected: PASS (all 15 tests)

Then run the full backend suite: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all pass (no regressions).

- [ ] **Step 8: Commit**

```bash
git add backend/app/services/report_export_service.py backend/app/api/reports.py backend/requirements.txt backend/tests/test_reports.py docs/decisions.md
git commit -m "feat: add GET /api/reports/monthly/export (xlsx download)"
```

---

### Task 4: Frontend — `api/reports.js`, hooks, `Reports.jsx` skeleton + Tổng hợp tab + routing

**Files:**
- Create: `frontend/src/api/reports.js`
- Create: `frontend/src/hooks/useMonthlyReport.js`
- Create: `frontend/src/pages/Reports.jsx`
- Modify: `frontend/src/router.jsx` — add `/reports` route inside `AppShell`
- Modify: `frontend/src/components/layout/AppShell.jsx` — add sidebar nav item
- Test: `frontend/src/pages/Reports.test.jsx`

**Interfaces:**
- Consumes: `Select`/`Input`/`Table`/`Button`/`PillTabs` components, `useDepartments`/`useEmployees` hooks (all pre-existing).
- Produces: `getMonthlyReport(params)`, `exportMonthlyReport(params)` (Task 5 also uses these two, plus adds `getOvertimeReport`); `useMonthlyReport(filters)` hook; `Reports.jsx` default export (Task 5 modifies this same file to add the other 2 tabs).

- [ ] **Step 1: Write the failing test**

Create `frontend/src/pages/Reports.test.jsx`:

```jsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import Reports from './Reports';

vi.mock('../api/reports', () => ({
  getMonthlyReport: vi.fn(),
  getOvertimeReport: vi.fn(),
  exportMonthlyReport: vi.fn(),
}));
vi.mock('../api/departments', () => ({ getDepartments: vi.fn() }));
vi.mock('../api/employees', () => ({ getEmployees: vi.fn() }));

import { getMonthlyReport, getOvertimeReport, exportMonthlyReport } from '../api/reports';
import { getDepartments } from '../api/departments';
import { getEmployees } from '../api/employees';

describe('Reports', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getDepartments.mockResolvedValue([{ id: 'd1', name: 'IT' }]);
    getEmployees.mockResolvedValue({ employees: [{ id: 'e1', full_name: 'Nguyen Van A' }], meta: { total: 1, page: 1, per_page: 200 } });
    getMonthlyReport.mockResolvedValue({
      period: '01/07/2026 - 31/07/2026',
      records: [
        { employee: { id: 'e1', full_name: 'Nguyen Van A' }, department: 'IT', shift: 'Ca sáng', on_time: 20, late: 1, absent: 0, incomplete: 1, total_working_days: 22 },
      ],
    });
    getOvertimeReport.mockResolvedValue({ period: '01/07/2026 - 31/07/2026', records: [] });
  });

  it('renders the summary table', async () => {
    render(<Reports />);
    expect(await screen.findByText('Nguyen Van A')).toBeInTheDocument();
    expect(screen.getByText('IT')).toBeInTheDocument();
  });

  it('calls getMonthlyReport with the current month/year by default', async () => {
    render(<Reports />);
    await screen.findByText('Nguyen Van A');
    expect(getMonthlyReport).toHaveBeenCalledWith(expect.objectContaining({ month: expect.any(Number), year: expect.any(Number) }));
  });

  it('exports Excel with the current filters', async () => {
    render(<Reports />);
    await screen.findByText('Nguyen Van A');
    fireEvent.click(screen.getByRole('button', { name: 'Xuất Excel' }));
    await waitFor(() => {
      expect(exportMonthlyReport).toHaveBeenCalledWith(expect.objectContaining({ month: expect.any(Number), year: expect.any(Number) }));
    });
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- --run Reports`
Expected: FAIL — cannot find module `./Reports` (and `../api/reports`).

- [ ] **Step 3: Implement `api/reports.js`**

Create `frontend/src/api/reports.js`:

```js
import { api } from './client';

export async function getMonthlyReport(params) {
  const { data } = await api.get('/api/reports/monthly', { params });
  return data.data;
}

export async function getOvertimeReport(params) {
  const { data } = await api.get('/api/reports/overtime', { params });
  return data.data;
}

export async function exportMonthlyReport(params) {
  const response = await api.get('/api/reports/monthly/export', { params, responseType: 'blob' });
  const disposition = response.headers['content-disposition'] || '';
  const match = disposition.match(/filename="?([^"]+)"?/);
  const filename = match ? match[1] : 'bao_cao.xlsx';
  const url = URL.createObjectURL(new Blob([response.data]));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
```

- [ ] **Step 4: Implement `useMonthlyReport` hook**

Create `frontend/src/hooks/useMonthlyReport.js`:

```js
import { useEffect, useState, useCallback } from 'react';
import { getMonthlyReport } from '../api/reports';

export function useMonthlyReport(filters) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getMonthlyReport(filters)
      .then(setData)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được báo cáo'))
      .finally(() => setLoading(false));
  }, [filters.month, filters.year, filters.start_date, filters.end_date, filters.dept_id, filters.emp_id]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { data, loading, error, refetch };
}
```

- [ ] **Step 5: Implement `Reports.jsx` (Tổng hợp tab only — Task 5 adds the other 2 tabs)**

Create `frontend/src/pages/Reports.jsx`:

```jsx
import { useState, useMemo } from 'react';
import PillTabs from '../components/navigation/PillTabs';
import Select from '../components/forms/Select';
import Input from '../components/forms/Input';
import Button from '../components/forms/Button';
import Table from '../components/data-display/Table';
import { useDepartments } from '../hooks/useDepartments';
import { useEmployees } from '../hooks/useEmployees';
import { useMonthlyReport } from '../hooks/useMonthlyReport';
import { exportMonthlyReport } from '../api/reports';

const SUMMARY_COLUMNS = [
  { key: 'full_name', label: 'Họ tên', render: (r) => <span className="font-semibold">{r.employee.full_name}</span> },
  { key: 'department', label: 'Phòng ban', render: (r) => r.department || '—' },
  { key: 'shift', label: 'Ca', render: (r) => r.shift || '—' },
  { key: 'on_time', label: 'Đúng giờ' },
  { key: 'late', label: 'Muộn' },
  { key: 'absent', label: 'Vắng' },
  { key: 'incomplete', label: 'Chưa hoàn tất' },
  { key: 'total_working_days', label: 'Tổng công' },
];

function Reports() {
  const today = new Date();
  const [tab, setTab] = useState('summary');
  const [month, setMonth] = useState(today.getMonth() + 1);
  const [year, setYear] = useState(today.getFullYear());
  const [customRange, setCustomRange] = useState(false);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [deptFilter, setDeptFilter] = useState('all');
  const [empFilter, setEmpFilter] = useState('all');
  const [exportError, setExportError] = useState('');

  const { departments } = useDepartments();
  const { employees } = useEmployees({ page: 1, per_page: 200 });

  const filters = useMemo(() => {
    const period = customRange && startDate && endDate ? { start_date: startDate, end_date: endDate } : { month, year };
    return {
      ...period,
      dept_id: deptFilter === 'all' ? undefined : deptFilter,
      emp_id: empFilter === 'all' ? undefined : empFilter,
    };
  }, [customRange, startDate, endDate, month, year, deptFilter, empFilter]);

  const { data: summary, loading: summaryLoading, error: summaryError } = useMonthlyReport(filters);

  function shiftMonth(delta) {
    let m = month + delta;
    let y = year;
    if (m < 1) { m = 12; y -= 1; }
    if (m > 12) { m = 1; y += 1; }
    setMonth(m);
    setYear(y);
  }

  async function handleExport() {
    setExportError('');
    try {
      await exportMonthlyReport(filters);
    } catch (err) {
      setExportError(err.response?.data?.error?.message || 'Không xuất được file Excel');
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-5">
        <div className="text-[22px] font-extrabold font-display">Báo cáo</div>
        <Button variant="primary" onClick={handleExport}>Xuất Excel</Button>
      </div>
      {exportError && <div className="text-[13px] text-danger mb-3">{exportError}</div>}

      <div className="mb-5">
        <PillTabs
          tabs={[
            { id: 'summary', label: 'Tổng hợp' },
            { id: 'department', label: 'Theo phòng ban' },
            { id: 'overtime', label: 'Overtime' },
          ]}
          activeId={tab}
          onSelect={setTab}
        />
      </div>

      <div className="bg-white border border-line rounded-xl p-5 mb-3.5">
        <div className="text-[12.5px] font-bold text-ink-400 mb-2.5">BỘ LỌC · KỲ BÁO CÁO</div>
        <div className="flex items-end gap-3.5 mb-3.5 flex-wrap">
          {!customRange ? (
            <div className="flex items-center gap-2">
              <button type="button" onClick={() => shiftMonth(-1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">‹</button>
              <div className="font-bold text-sm w-[70px] text-center">{month.toString().padStart(2, '0')}/{year}</div>
              <button type="button" onClick={() => shiftMonth(1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">›</button>
            </div>
          ) : (
            <>
              <Input label="Từ ngày" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
              <Input label="Đến ngày" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
            </>
          )}
          <button type="button" onClick={() => setCustomRange((v) => !v)} className="text-[13px] font-semibold text-primary">
            {customRange ? 'Dùng tháng/năm' : 'Kỳ tùy chỉnh'}
          </button>
        </div>
        <div className="grid grid-cols-2 gap-3.5">
          <Select label="Phòng ban" value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...departments.map((d) => ({ value: d.id, label: d.name }))]} />
          <Select label="Nhân viên" value={empFilter} onChange={(e) => setEmpFilter(e.target.value)} options={[{ value: 'all', label: 'Tất cả' }, ...employees.map((e) => ({ value: e.id, label: e.full_name }))]} />
        </div>
      </div>

      {tab === 'summary' && (
        summaryLoading || !summary ? <div className="text-sm text-ink-400">Đang tải...</div> :
        summaryError ? <div className="text-sm text-danger">{summaryError}</div> :
        <Table rowKey="_key" columns={SUMMARY_COLUMNS} rows={summary.records.map((r) => ({ ...r, _key: r.employee.id }))} />
      )}
    </div>
  );
}

export default Reports;
```

- [ ] **Step 6: Wire routing and sidebar**

Modify `frontend/src/router.jsx` — add the import alongside the other page imports:

```js
import Reports from './pages/Reports';
```

and add a new route to `AppShell`'s `children` array, after the `/devices` entry:

```js
{ path: '/reports', element: <Reports /> },
```

(the array becomes: `/`, `/dashboard`, `/organization`, `/employees`, `/calendar`, `/attendance`, `/devices`, `/reports` — `/reports` is the new last entry, inside `AppShell`, same as every other admin page).

Modify `frontend/src/components/layout/AppShell.jsx` — change the `lucide-react` import line from:

```js
import { LayoutDashboard, CalendarDays, ClipboardList, Users, Building2, Cpu, LogOut } from 'lucide-react';
```

to:

```js
import { LayoutDashboard, CalendarDays, ClipboardList, Users, Building2, Cpu, FileSpreadsheet, LogOut } from 'lucide-react';
```

and add a new entry to `NAV_ITEMS`, after the `/devices` entry:

```js
{ id: '/reports', label: 'Báo cáo', icon: FileSpreadsheet },
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Reports`
Expected: PASS (all 3 tests)

Then run the full frontend suite: `cd frontend && npm test -- --run`
Expected: all pass (no regressions).

- [ ] **Step 8: Commit**

```bash
git add frontend/src/api/reports.js frontend/src/hooks/useMonthlyReport.js frontend/src/pages/Reports.jsx frontend/src/pages/Reports.test.jsx frontend/src/router.jsx frontend/src/components/layout/AppShell.jsx
git commit -m "feat: add Reports page (Tổng hợp tab, period/filter, Excel export)"
```

---

### Task 5: Frontend — Theo phòng ban tab + Overtime tab

**Files:**
- Modify: `frontend/src/pages/Reports.jsx` — add department grouping + Overtime tab
- Create: `frontend/src/hooks/useOvertimeReport.js`
- Test: `frontend/src/pages/Reports.test.jsx` (append)

**Interfaces:**
- Consumes: `getOvertimeReport` (Task 4's `api/reports.js`), `summary` data from Task 4's `useMonthlyReport` (department grouping is derived client-side from this, no new API call).
- Produces: `useOvertimeReport(filters)` hook; `Reports.jsx`'s `department`/`overtime` tab bodies.

- [ ] **Step 1: Write the failing tests**

Append to `frontend/src/pages/Reports.test.jsx`:

```jsx
  it('renders the department tab grouped from summary data', async () => {
    render(<Reports />);
    await screen.findByText('Nguyen Van A');
    fireEvent.click(screen.getByRole('button', { name: 'Theo phòng ban' }));
    expect(await screen.findByText('IT')).toBeInTheDocument();
    expect(screen.getByText('1 nhân viên')).toBeInTheDocument();
  });

  it('renders the overtime tab', async () => {
    getOvertimeReport.mockResolvedValue({
      period: '01/07/2026 - 31/07/2026',
      records: [
        { employee: { id: 'e1', full_name: 'Nguyen Van A' }, department: 'IT', shift: 'Ca sáng', days: 3, hours: 6.5 },
      ],
    });
    render(<Reports />);
    await screen.findByText('Nguyen Van A');
    fireEvent.click(screen.getByRole('button', { name: 'Overtime' }));
    expect(await screen.findByText('6.5h')).toBeInTheDocument();
  });
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- --run Reports`
Expected: FAIL — "Theo phòng ban"/"Overtime" tab content not found (tabs exist from Task 4 but bodies are empty).

- [ ] **Step 3: Implement `useOvertimeReport` hook**

Create `frontend/src/hooks/useOvertimeReport.js` (identical shape to `useMonthlyReport.js`):

```js
import { useEffect, useState, useCallback } from 'react';
import { getOvertimeReport } from '../api/reports';

export function useOvertimeReport(filters) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getOvertimeReport(filters)
      .then(setData)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được báo cáo overtime'))
      .finally(() => setLoading(false));
  }, [filters.month, filters.year, filters.start_date, filters.end_date, filters.dept_id, filters.emp_id]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { data, loading, error, refetch };
}
```

- [ ] **Step 4: Add department grouping + Overtime tab to `Reports.jsx`**

Modify `frontend/src/pages/Reports.jsx`:

Add imports:

```js
import Card from '../components/data-display/Card';
import { useOvertimeReport } from '../hooks/useOvertimeReport';
```

Add the `OVERTIME_COLUMNS` constant alongside `SUMMARY_COLUMNS`:

```js
const OVERTIME_COLUMNS = [
  { key: 'full_name', label: 'Họ tên', render: (r) => <span className="font-semibold">{r.employee.full_name}</span> },
  { key: 'department', label: 'Phòng ban', render: (r) => r.department || '—' },
  { key: 'shift', label: 'Ca', render: (r) => r.shift || '—' },
  { key: 'days', label: 'Số ngày OT' },
  { key: 'hours', label: 'Tổng giờ OT', render: (r) => `${r.hours}h` },
];
```

Inside the `Reports` component, after the `useMonthlyReport` call, add:

```js
  const { data: overtime, loading: overtimeLoading, error: overtimeError } = useOvertimeReport(filters);

  const byDepartment = useMemo(() => {
    if (!summary) return [];
    const groups = {};
    for (const r of summary.records) {
      const name = r.department || 'Chưa gán';
      if (!groups[name]) groups[name] = { department: name, count: 0, on_time: 0, late: 0, absent: 0 };
      groups[name].count += 1;
      groups[name].on_time += r.on_time;
      groups[name].late += r.late;
      groups[name].absent += r.absent;
    }
    return Object.values(groups);
  }, [summary]);
```

Replace the closing `</div>` after the `{tab === 'summary' && (...)}` block with:

```jsx
      {tab === 'summary' && (
        summaryLoading || !summary ? <div className="text-sm text-ink-400">Đang tải...</div> :
        summaryError ? <div className="text-sm text-danger">{summaryError}</div> :
        <Table rowKey="_key" columns={SUMMARY_COLUMNS} rows={summary.records.map((r) => ({ ...r, _key: r.employee.id }))} />
      )}

      {tab === 'department' && (
        <div className="grid grid-cols-3 gap-4">
          {byDepartment.map((d) => (
            <Card key={d.department}>
              <div className="font-bold text-[15px]">{d.department}</div>
              <div className="text-xs text-ink-400 mb-3">{d.count} nhân viên</div>
              <div className="flex justify-between text-[13px] mb-1.5"><span className="text-success">Đúng giờ</span><strong>{d.on_time}</strong></div>
              <div className="flex justify-between text-[13px] mb-1.5"><span className="text-warning">Muộn</span><strong>{d.late}</strong></div>
              <div className="flex justify-between text-[13px]"><span className="text-danger">Vắng</span><strong>{d.absent}</strong></div>
            </Card>
          ))}
        </div>
      )}

      {tab === 'overtime' && (
        overtimeLoading || !overtime ? <div className="text-sm text-ink-400">Đang tải...</div> :
        overtimeError ? <div className="text-sm text-danger">{overtimeError}</div> :
        <Table rowKey="_key" columns={OVERTIME_COLUMNS} rows={overtime.records.map((r) => ({ ...r, _key: r.employee.id }))} />
      )}
    </div>
  );
}

export default Reports;
```

(this replaces the previous single `{tab === 'summary' && (...)}\n    </div>\n  );\n}\n\nexport default Reports;` tail of the file)

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Reports`
Expected: PASS (all 5 tests)

Then run the full frontend suite: `cd frontend && npm test -- --run`
Expected: all pass (no regressions).

- [ ] **Step 6: Commit**

```bash
git add frontend/src/pages/Reports.jsx frontend/src/hooks/useOvertimeReport.js frontend/src/pages/Reports.test.jsx
git commit -m "feat: add Theo phòng ban + Overtime tabs to Reports page"
```

---

After all 5 tasks: dispatch the final whole-branch review (per `superpowers:subagent-driven-development`), covering cross-task concerns such as — does the OT formula correctly use each record's *snapshotted* `shift_id` rather than the employee's current shift (Task 2, matches the 2026-07-22 shift-snapshot decision)? Does the export route's uncached call to `get_monthly_report` stay consistent with the cached JSON route's output for the same params? Does the frontend's `filters` object shape match exactly what `resolve_period` expects on the backend (`month`/`year` as numbers vs `start_date`/`end_date` as `YYYY-MM-DD` strings)? Then `superpowers:finishing-a-development-branch` (merge locally, keep the branch — per established preference).

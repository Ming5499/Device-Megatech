# Dashboard — banner cảnh báo chưa chấm công quá 30 phút Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm banner cảnh báo trên Dashboard hiển thị số nhân viên chưa chấm công quá 30 phút sau giờ vào ca (DASH-06).

**Architecture:** Backend thêm field mới `stats.late_no_checkin` vào `GET /api/dashboard/summary` hiện có (cùng cache 30s, không đổi route). Thuật toán xử lý cả ca thường và ca qua đêm, dùng đúng convention date-anchoring mà `remote_checkin` đã thiết lập. Frontend render banner có điều kiện dựa trên field mới.

**Tech Stack:** Không thêm dependency nào.

## Global Constraints

- Không đổi/xoá `stats.absent` hiện có trong `dashboard_service.py` — field mới `late_no_checkin` tách biệt, ngữ nghĩa khác (có yếu tố thời gian "30 phút sau giờ vào ca", `absent` thì không).
- Ca qua đêm (`shift.is_overnight = True`) phải kiểm tra cả occurrence bắt đầu hôm nay VÀ occurrence bắt đầu hôm qua (nếu vẫn đang "chạy" qua sáng nay) — record của ca qua đêm neo theo ngày ca *bắt đầu*, đúng convention `remote_checkin`/`_find_attendance_record` đã dùng (`attendance_service.py:33`, `:406-414`).
- Banner không có cutoff khi hết giờ ca — một khi tính là "chưa chấm công quá 30 phút", vẫn tính tới khi họ chấm công hoặc hết ngày.
- Banner chỉ hiển thị số lượng, không có danh sách tên.
- `_compute_dashboard_summary` phải nhận tham số `now: datetime | None = None` (mặc định `datetime.now(VN_TZ)`) để test được các mốc thời gian tương đối mà không phụ thuộc đồng hồ thật lúc chạy test — đúng pattern `remote_checkin` (`attendance_service.py:377-383`) đã dùng.

---

### Task 1: Backend — `late_no_checkin` trong `dashboard_service.py`

**Files:**
- Modify: `backend/app/services/dashboard_service.py`
- Test: `backend/tests/test_dashboard.py`

**Interfaces:**
- Modify: `_compute_dashboard_summary(db: AsyncSession, now: datetime | None = None) -> dict` (was `(db: AsyncSession) -> dict`) — response thêm `stats.late_no_checkin: int`. Không có consumer nào khác ngoài `get_dashboard_summary` trong cùng file.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_dashboard.py` (sau `test_dashboard_summary_is_cached_for_30_seconds`):

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_dashboard.py -v -k late_no_checkin`
Expected: FAIL — `TypeError: _compute_dashboard_summary() got an unexpected keyword argument 'now'` (function doesn't accept `now` yet) for all 5 new tests.

- [ ] **Step 3: Update `backend/app/services/dashboard_service.py`**

Change the import line at the top from:

```python
from datetime import datetime
```

to:

```python
from datetime import datetime, timedelta
```

Replace the function signature and the first 2 lines of `_compute_dashboard_summary`:

```python
async def _compute_dashboard_summary(db: AsyncSession, now: datetime | None = None) -> dict:
    now = now or datetime.now(VN_TZ)
    today = now.date()
    yesterday = today - timedelta(days=1)
    isoweekday = today.isoweekday()
    isoweekday_yesterday = yesterday.isoweekday()
```

(this replaces the existing `today = datetime.now(VN_TZ).date()` / `isoweekday = today.isoweekday()` lines)

Right after the existing block that computes `absent` (the `absent = sum(...)` line, before the `dept_ids = ...` line), insert:

```python
    checked_in_today_emp_ids = {r.employee_id for r in records if r.check_in_time is not None}

    overnight_shift_ids = {s.id for s in shifts if s.is_overnight}
    yesterday_records = []
    if overnight_shift_ids:
        yesterday_records = (
            await db.execute(
                select(AttendanceRecord).where(
                    AttendanceRecord.date == yesterday,
                    AttendanceRecord.shift_id.in_(overnight_shift_ids),
                )
            )
        ).scalars().all()
    checked_in_yesterday_emp_ids = {r.employee_id for r in yesterday_records if r.check_in_time is not None}

    late_no_checkin_ids = set()
    for e in employees_with_shift:
        shift = shift_by_id.get(e.shift_id)
        if shift is None:
            continue

        if isoweekday in shift.working_days:
            start_dt = datetime.combine(today, shift.start_time, tzinfo=VN_TZ)
            if now >= start_dt + timedelta(minutes=30) and e.id not in checked_in_today_emp_ids:
                late_no_checkin_ids.add(e.id)

        if shift.is_overnight and isoweekday_yesterday in shift.working_days:
            start_dt = datetime.combine(yesterday, shift.start_time, tzinfo=VN_TZ)
            if now >= start_dt + timedelta(minutes=30) and e.id not in checked_in_yesterday_emp_ids:
                late_no_checkin_ids.add(e.id)

    late_no_checkin = len(late_no_checkin_ids)
```

In the final `return` statement, add `"late_no_checkin": late_no_checkin,` to the `stats` dict, right after `"absent": absent,`:

```python
        "stats": {
            "total_employees": total_employees,
            "on_time": on_time,
            "late": late,
            "remote": remote,
            "absent": absent,
            "late_no_checkin": late_no_checkin,
        },
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_dashboard.py -v`
Expected: all tests pass (4 pre-existing + 5 new).

- [ ] **Step 5: Run the full backend suite**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all pass, no regressions (count = previous total + 5).

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/dashboard_service.py backend/tests/test_dashboard.py
git commit -m "feat: add late_no_checkin count to dashboard summary (DASH-06)"
```

---

### Task 2: Frontend — banner trên `Dashboard.jsx`

**Files:**
- Modify: `frontend/src/pages/Dashboard.jsx`
- Test: `frontend/src/pages/Dashboard.test.jsx`

**Interfaces:**
- Consumes: `data.stats.late_no_checkin` (Task 1's response field, qua `useDashboardSummary` hook đã có sẵn — không cần đổi hook).

- [ ] **Step 1: Write the failing tests**

Modify `frontend/src/pages/Dashboard.test.jsx` — append 2 tests vào `describe('Dashboard', ...)` block:

```javascript
  it('shows the late-no-checkin banner when count is greater than 0', async () => {
    getDashboardSummary.mockResolvedValue({ ...SAMPLE, stats: { ...SAMPLE.stats, late_no_checkin: 3 } });
    render(<Dashboard />);
    expect(await screen.findByText(/3 nhân viên chưa chấm công quá 30 phút vào ca/)).toBeInTheDocument();
  });

  it('does not show the late-no-checkin banner when count is 0', async () => {
    getDashboardSummary.mockResolvedValue({ ...SAMPLE, stats: { ...SAMPLE.stats, late_no_checkin: 0 } });
    render(<Dashboard />);
    await screen.findByText('42');
    expect(screen.queryByText(/chưa chấm công quá 30 phút/)).not.toBeInTheDocument();
  });
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- --run Dashboard`
Expected: FAIL — the 2 new tests fail (banner text not found / found unexpectedly, since `Dashboard.jsx` doesn't render it yet). The pre-existing 2 tests still pass.

- [ ] **Step 3: Update `frontend/src/pages/Dashboard.jsx`**

Insert this block right after the closing `</div>` of the `mb-6` header block (the one containing "Tổng quan"/`{data.date}`) and right before the `<div className="grid grid-cols-4 gap-4 mb-6">` KPI cards row:

```jsx
      {data.stats.late_no_checkin > 0 && (
        <div className="bg-warning-tint text-[#8A6D1A] rounded-xl px-4 py-3 mb-6 text-[13.5px] font-semibold">
          ⚠ {data.stats.late_no_checkin} nhân viên chưa chấm công quá 30 phút vào ca
        </div>
      )}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Dashboard`
Expected: all 4 tests pass (2 pre-existing + 2 new).

- [ ] **Step 5: Run the full frontend suite**

Run: `cd frontend && npm test -- --run`
Expected: all pass, no regressions, output pristine.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/pages/Dashboard.jsx frontend/src/pages/Dashboard.test.jsx
git commit -m "feat: show late-no-checkin alert banner on Dashboard (DASH-06)"
```

---

After both tasks: dispatch a task review for each (per `superpowers:subagent-driven-development`), then a final whole-branch review covering: does the overnight-shift lookback genuinely never double-count an employee across both occurrence checks? Does the new `AttendanceRecord` query for yesterday stay scoped only to overnight shift IDs (no full-table scan of yesterday's data)? Then `superpowers:finishing-a-development-branch`.

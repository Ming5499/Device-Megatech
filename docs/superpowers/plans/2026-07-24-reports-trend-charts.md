# Biểu đồ xu hướng trong Reports Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm tab "Biểu đồ" vào trang Reports, hiển thị xu hướng đúng giờ/muộn/vắng (cột) và giờ OT (đường) qua 6 tháng gần nhất (RPT-06).

**Architecture:** Backend thêm 1 endpoint mới tổng hợp lại `get_monthly_report_cached`/`get_overtime_report` đã có cho N tháng liên tiếp — không viết lại logic tính status/OT. Frontend thêm `recharts` (dependency mới), 1 hook mới theo đúng pattern `useMonthlyReport`/`useOvertimeReport`, và 1 tab mới trong `Reports.jsx` gồm 2 chart + 1 bảng dữ liệu tóm tắt (bảng bắt buộc theo kết quả kiểm tra màu bên dưới, không phải tùy chọn).

**Tech Stack:** `recharts` (cài mới qua `npm install recharts`, để npm tự chọn phiên bản mới nhất tương thích React 18 đang dùng — không ghim version cụ thể trong plan).

## Global Constraints

- Không viết lại logic tính `on_time`/`late`/`absent`/`incomplete`/giờ OT — chỉ gọi lại `get_monthly_report_cached`/`get_overtime_report` đã có cho từng tháng rồi cộng tổng.
- Màu biểu đồ dùng **đúng màu status đã có sẵn trong dự án** (không tự chọn màu mới): Đúng giờ `#43A047` (success), Muộn `#FBC02D` (warning), Vắng `#E53935` (danger), Giờ OT `#2E7D32` (primary) — khớp `tailwind.config.js` và `STATUS_META` đã dùng xuyên suốt Calendar/Dashboard/Reports.
- **Đã chạy `dataviz` skill's validator** (`node scripts/validate_palette.js "#43A047,#FBC02D,#E53935" --mode light`) trên bộ 3 màu status hiện có: PASS chroma/CVD-separation/normal-vision, nhưng **FAIL lightness band** và **WARN contrast vs surface** cho riêng màu `#FBC02D` (Muộn) khi dùng làm mark tô đặc trên biểu đồ (khác với dùng làm text/pill nhỏ như hiện tại). Đây là màu đã có sẵn toàn dự án — **không đổi màu** (phạm vi ngoài sub-project này), mà bù bằng 2 việc bắt buộc: (a) cột "Muộn" phải có **label giá trị trực tiếp** (không phải màu, dùng ink token) để tạo "relief" theo đúng khuyến nghị của skill; (b) **bảng dữ liệu tóm tắt phải tồn tại** cạnh biểu đồ (không phải optional) — đây chính là "table view" mà skill yêu cầu khi có WARN contrast.
- Không dùng biểu đồ 2 trục y (dual-axis) — cột (số lượng) và đường (giờ OT) là 2 chart tách biệt, không gộp chung.
- Không dùng `ResponsiveContainer` của recharts — dùng width/height cố định (`720x300`) để tránh vấn đề đã biết của recharts+jsdom trong test (jsdom trả kích thước 0x0 cho container, khiến `ResponsiveContainer` không render children).

---

### Task 1: Backend — `GET /api/reports/trend`

**Files:**
- Modify: `backend/app/services/report_service.py`
- Modify: `backend/app/api/reports.py`
- Test: `backend/tests/test_reports.py`

**Interfaces:**
- Produces: `report_service.get_report_trend(db: AsyncSession, months: int, dept_id: str | None, emp_id: str | None, today: date | None = None) -> dict` — trả `{"months": [{"month": int, "year": int, "label": "MM/YYYY", "on_time": int, "late": int, "absent": int, "incomplete": int, "overtime_hours": float}, ...]}`, sắp cũ→mới, kết thúc ở tháng của `today` (mặc định `date.today()` — tham số `today` chỉ để test kiểm soát mốc thời gian, giống pattern `now` injection đã dùng ở `remote_checkin`/dashboard's `_compute_dashboard_summary`).
- Route: `GET /api/reports/trend?months=6&dept_id=&emp_id=`, `require_role("DIRECTOR", "HR")` (giống `/monthly`, `/overtime`).

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_reports.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_reports.py -v -k trend`
Expected: FAIL — `AttributeError: module 'app.services.report_service' has no attribute 'get_report_trend'` for the 3 service-level tests; the role-forbidden test fails with `404 Not Found` (no `/api/reports/trend` route yet).

- [ ] **Step 3: Add `get_report_trend` to `backend/app/services/report_service.py`**

Append at the end of the file:

```python
async def get_report_trend(
    db: AsyncSession, months: int, dept_id: str | None, emp_id: str | None, today: date | None = None
) -> dict:
    today = today or date.today()
    result_months = []
    for i in range(months - 1, -1, -1):
        y = today.year
        m = today.month - i
        while m < 1:
            m += 12
            y -= 1
        start = date(y, m, 1)
        last_day = calendar.monthrange(y, m)[1]
        end = date(y, m, last_day)

        monthly = await get_monthly_report_cached(db, start, end, dept_id, emp_id)
        overtime = await get_overtime_report(db, start, end, dept_id, emp_id)

        on_time = sum(r["on_time"] for r in monthly["records"])
        late = sum(r["late"] for r in monthly["records"])
        absent = sum(r["absent"] for r in monthly["records"])
        incomplete = sum(r["incomplete"] for r in monthly["records"])
        overtime_hours = round(sum(r["hours"] for r in overtime["records"]), 1)

        result_months.append({
            "month": m,
            "year": y,
            "label": f"{m:02d}/{y}",
            "on_time": on_time,
            "late": late,
            "absent": absent,
            "incomplete": incomplete,
            "overtime_hours": overtime_hours,
        })
    return {"months": result_months}
```

- [ ] **Step 4: Add the route to `backend/app/api/reports.py`**

Append at the end of the file:

```python
@router.get("/trend")
async def get_trend(
    months: int = Query(default=6, ge=1, le=12),
    dept_id: str | None = None,
    emp_id: str | None = None,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    result = await report_service.get_report_trend(db, months, dept_id, emp_id)
    return success_response(result)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_reports.py -v -k trend`
Expected: 4 passed.

- [ ] **Step 6: Run the full backend suite**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all pass, no regressions (count = previous total + 4).

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/report_service.py backend/app/api/reports.py backend/tests/test_reports.py
git commit -m "feat: add GET /api/reports/trend for monthly attendance/OT trend (RPT-06)"
```

---

### Task 2: Frontend — Tab "Biểu đồ" với recharts

**Files:**
- Modify: `frontend/package.json` (via `npm install`, not hand-edited)
- Create: `frontend/src/api/reports.js` — thêm `getReportTrend(params)` (file đã tồn tại, chỉ thêm hàm)
- Create: `frontend/src/hooks/useReportTrend.js`
- Modify: `frontend/src/pages/Reports.jsx`
- Test: `frontend/src/pages/Reports.test.jsx`

**Interfaces:**
- Consumes: `GET /api/reports/trend` (Task 1) via `getReportTrend(params)`.

- [ ] **Step 1: Install recharts**

Run: `cd frontend && npm install recharts`
Expected: `package.json`/`package-lock.json` updated with a new `recharts` dependency, no errors.

- [ ] **Step 2: Write the failing tests**

Modify `frontend/src/pages/Reports.test.jsx`:

Add `getReportTrend: vi.fn()` to the existing `vi.mock('../api/reports', ...)` factory:

```javascript
vi.mock('../api/reports', () => ({
  getMonthlyReport: vi.fn(),
  getOvertimeReport: vi.fn(),
  exportMonthlyReport: vi.fn(),
  getReportTrend: vi.fn(),
}));
```

Add `getReportTrend` to the existing import line:

```javascript
import { getMonthlyReport, getOvertimeReport, exportMonthlyReport, getReportTrend } from '../api/reports';
```

In the shared `beforeEach`, add a default resolved value right after the existing `getOvertimeReport.mockResolvedValue(...)` line (every test that switches tabs could otherwise hit an unhandled `undefined.then`):

```javascript
    getReportTrend.mockResolvedValue({ months: [] });
```

Append 2 new tests to the `describe('Reports', ...)` block:

```javascript
  it('renders the trend tab with the summary table from fetched data', async () => {
    getReportTrend.mockResolvedValue({
      months: [
        { month: 6, year: 2026, label: '06/2026', on_time: 18, late: 2, absent: 1, incomplete: 0, overtime_hours: 4.5 },
        { month: 7, year: 2026, label: '07/2026', on_time: 20, late: 1, absent: 0, incomplete: 1, overtime_hours: 6.5 },
      ],
    });
    render(<Reports />);
    await screen.findAllByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: 'Biểu đồ' }));

    expect(await screen.findByText('4.5h')).toBeInTheDocument();
    expect(screen.getByText('6.5h')).toBeInTheDocument();
  });

  it('calls getReportTrend with the current department/employee filters', async () => {
    render(<Reports />);
    await screen.findAllByText('Nguyen Van A');

    fireEvent.click(screen.getByRole('button', { name: 'Biểu đồ' }));

    await waitFor(() => {
      expect(getReportTrend).toHaveBeenCalledWith(expect.objectContaining({ months: 6 }));
    });
  });
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd frontend && npm test -- --run Reports`
Expected: FAIL — the 2 new tests fail (no "Biểu đồ" tab button exists yet). The 5 pre-existing tests still pass.

- [ ] **Step 4: Add `getReportTrend` to `frontend/src/api/reports.js`**

Append at the end of the file:

```javascript
export async function getReportTrend(params) {
  const { data } = await api.get('/api/reports/trend', { params });
  return data.data;
}
```

- [ ] **Step 5: Create `frontend/src/hooks/useReportTrend.js`**

```javascript
import { useEffect, useState, useCallback } from 'react';
import { getReportTrend } from '../api/reports';

export function useReportTrend(filters) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getReportTrend(filters)
      .then(setData)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được biểu đồ xu hướng'))
      .finally(() => setLoading(false));
  }, [filters.months, filters.dept_id, filters.emp_id]);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { data, loading, error, refetch };
}
```

- [ ] **Step 6: Wire the "Biểu đồ" tab into `frontend/src/pages/Reports.jsx`**

Add imports at the top of the file:

```javascript
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, LabelList } from 'recharts';
import { useReportTrend } from '../hooks/useReportTrend';
```

Add a new columns constant, alongside `SUMMARY_COLUMNS`/`OVERTIME_COLUMNS`:

```javascript
const TREND_COLUMNS = [
  { key: 'label', label: 'Tháng', render: (r) => <span className="font-semibold">{r.label}</span> },
  { key: 'on_time', label: 'Đúng giờ' },
  { key: 'late', label: 'Muộn' },
  { key: 'absent', label: 'Vắng' },
  { key: 'overtime_hours', label: 'Giờ OT', render: (r) => `${r.overtime_hours}h` },
];
```

Add the tab to the existing `PillTabs` `tabs` array:

```javascript
          tabs={[
            { id: 'summary', label: 'Tổng hợp' },
            { id: 'department', label: 'Theo phòng ban' },
            { id: 'overtime', label: 'Overtime' },
            { id: 'trend', label: 'Biểu đồ' },
          ]}
```

Add the trend data hook call, right after the existing `useOvertimeReport` call:

```javascript
  const { data: trend, loading: trendLoading, error: trendError } = useReportTrend({
    months: 6,
    dept_id: deptFilter === 'all' ? undefined : deptFilter,
    emp_id: empFilter === 'all' ? undefined : empFilter,
  });
```

Add the tab body, right after the existing `{tab === 'overtime' && (...)}` block:

```jsx
      {tab === 'trend' && (
        trendLoading ? <div className="text-sm text-ink-400">Đang tải...</div> :
        trendError ? <div className="text-sm text-danger">{trendError}</div> :
        !trend ? <div className="text-sm text-ink-400">Đang tải...</div> :
        <div className="flex flex-col gap-4">
          <div className="bg-white border border-line rounded-xl p-5 overflow-x-auto">
            <div className="text-[15.5px] font-bold font-display mb-3.5">Đúng giờ / Muộn / Vắng theo tháng</div>
            <BarChart width={720} height={300} data={trend.months}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="label" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="on_time" name="Đúng giờ" fill="#43A047" radius={[4, 4, 0, 0]} />
              <Bar dataKey="late" name="Muộn" fill="#FBC02D" radius={[4, 4, 0, 0]}>
                <LabelList dataKey="late" position="top" fill="#1A2226" fontSize={11} />
              </Bar>
              <Bar dataKey="absent" name="Vắng" fill="#E53935" radius={[4, 4, 0, 0]} />
            </BarChart>
          </div>

          <div className="bg-white border border-line rounded-xl p-5 overflow-x-auto">
            <div className="text-[15.5px] font-bold font-display mb-3.5">Giờ tăng ca theo tháng</div>
            <LineChart width={720} height={300} data={trend.months}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="label" tick={{ fontSize: 12 }} />
              <YAxis tick={{ fontSize: 12 }} />
              <Tooltip />
              <Line type="monotone" dataKey="overtime_hours" name="Giờ OT" stroke="#2E7D32" strokeWidth={2} dot={{ r: 4 }} />
            </LineChart>
          </div>

          <div className="bg-white border border-line rounded-xl overflow-x-auto">
            <Table rowKey="label" columns={TREND_COLUMNS} rows={trend.months} />
          </div>
        </div>
      )}
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Reports`
Expected: all 7 tests pass (5 pre-existing + 2 new).

- [ ] **Step 8: Run the full frontend suite**

Run: `cd frontend && npm test -- --run`
Expected: all pass, no regressions, output pristine.

- [ ] **Step 9: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/api/reports.js frontend/src/hooks/useReportTrend.js frontend/src/pages/Reports.jsx frontend/src/pages/Reports.test.jsx
git commit -m "feat: add trend charts (recharts) + summary table to Reports (RPT-06)"
```

---

After both tasks: dispatch a task review for each (per `superpowers:subagent-driven-development`), then a final whole-branch review covering: does the new `/trend` endpoint's per-month aggregation genuinely match summing the same period via the existing `/monthly` and `/overtime` endpoints directly (no double-counting or off-by-one month boundaries)? Does the data table + "Muộn" direct label actually give the WARN'd warning-yellow enough visual relief in practice (not just in theory)? Does adding `recharts` introduce any bundle-size or build concern worth flagging? Then `superpowers:finishing-a-development-branch`.

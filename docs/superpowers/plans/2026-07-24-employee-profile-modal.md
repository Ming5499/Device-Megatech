# Modal profile nhân viên Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Click vào tên nhân viên trong trang Nhân viên mở modal xem mini calendar cá nhân + thống kê tháng (EMP-08).

**Architecture:** Thuần frontend — tái dùng nguyên `GET /api/attendance/calendar` và `GET /api/reports/monthly` (cả hai đã hỗ trợ `emp_id`, không đổi backend). Modal mới nằm inline trong `Employees.jsx`, khớp convention hiện có (mọi trang tự chứa modal của nó trong cùng file).

**Tech Stack:** Không thêm dependency.

## Global Constraints

- Không sửa backend — cả 2 endpoint cần thiết đã hỗ trợ `emp_id` sẵn.
- Modal chỉ xem, không sửa chấm công (không click-vào-ô-để-sửa như trang Calendar chính).
- `profileCalendar.employees` rỗng (nhân viên chưa có bản ghi chấm công tháng đó) → hiện text `"Chưa có dữ liệu chấm công tháng này"`, không crash trên `employees[0]` undefined.
- `profileReport.records` rỗng (nhân viên chưa được gán ca) → hiện text `"Chưa có thống kê (nhân viên chưa được gán ca)"`, không crash trên `records[0]` undefined.
- Không tách modal thành component file riêng — giữ inline trong `Employees.jsx`, khớp convention `Kiosk.jsx`/`Calendar.jsx`/`Settings.jsx` đã có.

---

### Task 1: Modal profile nhân viên trong `Employees.jsx`

**Files:**
- Modify: `frontend/src/pages/Employees.jsx`
- Test: `frontend/src/pages/Employees.test.jsx`

**Interfaces:**
- Consumes: `getCalendar(month, year, filters)` (`frontend/src/api/attendance.js`, đã có — trả `{month, year, working_days, employees: [{id, full_name, department, shift, calendar: {"YYYY-MM-DD": {id, status}}}]}`); `getMonthlyReport(params)` (`frontend/src/api/reports.js`, đã có — trả `{period, records: [{employee, department, shift, on_time, late, absent, incomplete, total_working_days}]}`); `STATUS_META` (`frontend/src/lib/statusMeta.js`, đã có).

- [ ] **Step 1: Write the failing tests**

Modify `frontend/src/pages/Employees.test.jsx`:

Add 2 new `vi.mock` factories (sau `vi.mock('../api/offices', ...)`):

```javascript
vi.mock('../api/attendance', () => ({ getCalendar: vi.fn() }));
vi.mock('../api/reports', () => ({ getMonthlyReport: vi.fn() }));
```

Add the 2 new imports (sau `import { getOffices } from '../api/offices';`):

```javascript
import { getCalendar } from '../api/attendance';
import { getMonthlyReport } from '../api/reports';
```

Append 3 new tests to the `describe('Employees', ...)` block:

```javascript
  it('opens the profile modal and loads calendar + monthly stats when clicking an employee name', async () => {
    getCalendar.mockResolvedValue({
      month: 7,
      year: 2026,
      working_days: [1, 2, 3, 4, 5],
      employees: [
        {
          id: 'e1', full_name: 'Nguyen Van A', department: 'IT', shift: 'Ca sáng',
          calendar: { '2026-07-01': { id: 'r1', status: 'on_time' } },
        },
      ],
    });
    getMonthlyReport.mockResolvedValue({
      period: '01/07/2026 - 31/07/2026',
      records: [
        {
          employee: { id: 'e1', full_name: 'Nguyen Van A' }, department: 'IT', shift: 'Ca sáng',
          on_time: 20, late: 2, absent: 1, incomplete: 0, total_working_days: 23,
        },
      ],
    });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByText('Nguyen Van A'));

    await waitFor(() => {
      expect(getCalendar).toHaveBeenCalledWith(expect.any(Number), expect.any(Number), { emp_id: 'e1' });
      expect(getMonthlyReport).toHaveBeenCalledWith(expect.objectContaining({ emp_id: 'e1' }));
    });
    expect(await screen.findByText('20')).toBeInTheDocument();
  });

  it('shows a fallback message when the employee has no attendance data this month', async () => {
    getCalendar.mockResolvedValue({ month: 7, year: 2026, working_days: [], employees: [] });
    getMonthlyReport.mockResolvedValue({ period: '01/07/2026 - 31/07/2026', records: [] });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByText('Nguyen Van A'));

    expect(await screen.findByText('Chưa có dữ liệu chấm công tháng này')).toBeInTheDocument();
    expect(await screen.findByText('Chưa có thống kê (nhân viên chưa được gán ca)')).toBeInTheDocument();
  });

  it('refetches calendar and report data when navigating to a different month', async () => {
    getCalendar.mockResolvedValue({ month: 7, year: 2026, working_days: [], employees: [] });
    getMonthlyReport.mockResolvedValue({ period: '01/07/2026 - 31/07/2026', records: [] });
    render(<Employees />);
    await screen.findByText('Nguyen Van A');

    fireEvent.click(screen.getByText('Nguyen Van A'));
    await waitFor(() => expect(getCalendar).toHaveBeenCalledTimes(1));

    fireEvent.click(screen.getByRole('button', { name: '‹' }));

    await waitFor(() => expect(getCalendar).toHaveBeenCalledTimes(2));
    expect(getMonthlyReport).toHaveBeenCalledTimes(2);
  });
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- --run Employees`
Expected: FAIL — the 3 new tests fail (no profile modal exists yet, clicking the name does nothing, `getCalendar`/`getMonthlyReport` never called). The 3 pre-existing tests still pass.

- [ ] **Step 3: Update `frontend/src/pages/Employees.jsx`**

Update the top import line from:

```javascript
import { useState } from 'react';
```

to:

```javascript
import { useState, useEffect } from 'react';
```

Add 3 new imports (after the existing `import { createEmployee, ... } from '../api/employees';` line):

```javascript
import { getCalendar } from '../api/attendance';
import { getMonthlyReport } from '../api/reports';
import { STATUS_META } from '../lib/statusMeta';
```

Add new state, right after the existing `const [photoError, setPhotoError] = useState('');` line:

```javascript
  const [profileEmp, setProfileEmp] = useState(null);
  const [profileMonth, setProfileMonth] = useState(new Date().getMonth() + 1);
  const [profileYear, setProfileYear] = useState(new Date().getFullYear());
  const [profileCalendar, setProfileCalendar] = useState(null);
  const [profileReport, setProfileReport] = useState(null);
  const [profileLoading, setProfileLoading] = useState(false);
```

Add new functions, right after the existing `handlePhotoUpload` function:

```javascript
  function openProfile(emp) {
    const now = new Date();
    setProfileEmp(emp);
    setProfileMonth(now.getMonth() + 1);
    setProfileYear(now.getFullYear());
  }

  function closeProfile() {
    setProfileEmp(null);
    setProfileCalendar(null);
    setProfileReport(null);
  }

  function shiftProfileMonth(delta) {
    let m = profileMonth + delta;
    let y = profileYear;
    if (m < 1) { m = 12; y -= 1; }
    if (m > 12) { m = 1; y += 1; }
    setProfileMonth(m);
    setProfileYear(y);
  }

  useEffect(() => {
    if (!profileEmp) return;
    setProfileLoading(true);
    Promise.all([
      getCalendar(profileMonth, profileYear, { emp_id: profileEmp.id }),
      getMonthlyReport({ month: profileMonth, year: profileYear, emp_id: profileEmp.id }),
    ])
      .then(([calendar, report]) => {
        setProfileCalendar(calendar);
        setProfileReport(report);
      })
      .finally(() => setProfileLoading(false));
  }, [profileEmp, profileMonth, profileYear]);
```

Replace the `full_name` column definition:

```javascript
          { key: 'full_name', label: 'Họ tên', render: (e) => <span className="font-semibold">{e.full_name}</span> },
```

with:

```javascript
          {
            key: 'full_name',
            label: 'Họ tên',
            render: (e) => (
              <span className="font-semibold text-primary cursor-pointer" onClick={() => openProfile(e)}>
                {e.full_name}
              </span>
            ),
          },
```

Add the new Modal, right after the closing `</Modal>` of the existing create/edit modal (before the final `</div>` that closes the component's root):

```jsx
      <Modal
        open={!!profileEmp}
        title={profileEmp?.full_name || ''}
        onClose={closeProfile}
        footer={<Button variant="secondary" onClick={closeProfile}>Đóng</Button>}
      >
        {profileEmp && (
          <div className="min-w-[420px]">
            <div className="flex items-center justify-between mb-4">
              <button type="button" onClick={() => shiftProfileMonth(-1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">‹</button>
              <div className="font-bold text-sm">{String(profileMonth).padStart(2, '0')}/{profileYear}</div>
              <button type="button" onClick={() => shiftProfileMonth(1)} className="w-[30px] h-[30px] rounded-lg border border-line flex items-center justify-center bg-white">›</button>
            </div>

            {profileLoading && <div className="text-sm text-ink-400 mb-4">Đang tải...</div>}

            {!profileLoading && profileCalendar && (
              profileCalendar.employees.length === 0 ? (
                <div className="text-sm text-ink-400 mb-4">Chưa có dữ liệu chấm công tháng này</div>
              ) : (
                <div className="flex gap-1 flex-wrap mb-4">
                  {Array.from({ length: new Date(profileYear, profileMonth, 0).getDate() }, (_, i) => i + 1).map((d) => {
                    const dateKey = `${profileYear}-${String(profileMonth).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
                    const cell = profileCalendar.employees[0].calendar[dateKey];
                    const meta = cell ? STATUS_META[cell.status] : null;
                    return (
                      <div key={d} className="flex flex-col items-center gap-0.5">
                        <span className="text-[10px] text-ink-400">{d}</span>
                        <span className={`inline-flex w-6 h-5 rounded-[5px] items-center justify-center text-[10.5px] font-bold ${meta ? meta.className : 'bg-surface-sunken text-ink-400'}`}>
                          {meta ? meta.code : ''}
                        </span>
                      </div>
                    );
                  })}
                </div>
              )
            )}

            {!profileLoading && profileReport && (
              profileReport.records.length === 0 ? (
                <div className="text-sm text-ink-400">Chưa có thống kê (nhân viên chưa được gán ca)</div>
              ) : (
                <div className="grid grid-cols-3 gap-3">
                  <div>
                    <span className="text-ink-400 text-xs">Đúng giờ</span>
                    <div className="font-bold text-lg">{profileReport.records[0].on_time}</div>
                  </div>
                  <div>
                    <span className="text-ink-400 text-xs">Muộn</span>
                    <div className="font-bold text-lg">{profileReport.records[0].late}</div>
                  </div>
                  <div>
                    <span className="text-ink-400 text-xs">Vắng</span>
                    <div className="font-bold text-lg">{profileReport.records[0].absent}</div>
                  </div>
                  <div>
                    <span className="text-ink-400 text-xs">Chưa hoàn tất</span>
                    <div className="font-bold text-lg">{profileReport.records[0].incomplete}</div>
                  </div>
                  <div>
                    <span className="text-ink-400 text-xs">Tổng ngày công</span>
                    <div className="font-bold text-lg">{profileReport.records[0].total_working_days}</div>
                  </div>
                </div>
              )
            )}
          </div>
        )}
      </Modal>
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Employees`
Expected: all 6 tests pass (3 pre-existing + 3 new).

- [ ] **Step 5: Run the full frontend suite**

Run: `cd frontend && npm test -- --run`
Expected: all pass, no regressions, output pristine.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/pages/Employees.jsx frontend/src/pages/Employees.test.jsx
git commit -m "feat: add employee profile modal (mini calendar + monthly stats) (EMP-08)"
```

---

After the task: dispatch a task review (per `superpowers:subagent-driven-development`). Given this is a single-task plan touching one file, the task review doubles as the final review — no separate whole-branch review needed, but do confirm: does the new modal genuinely never call the edit-modal's `submit`/`openEdit` handlers (no accidental cross-wiring since both modals now live in the same file)? Does clicking a name while the create/edit modal is already open behave sensibly (two modals open at once, or does one need to close first)? Then `superpowers:finishing-a-development-branch`.

# Kiosk header — đồng hồ thực + logo/tên công ty Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm đồng hồ thực (KIOSK-05) và tên công ty + logo (KIOSK-07) vào header của màn hình Kiosk (`/kiosk`).

**Architecture:** Backend thêm 1 endpoint kiosk-scoped mới (`GET /api/kiosk/company-info`, gate bằng cookie `fuwa_kiosk_token` qua `get_kiosk_context` — không dùng `/api/settings` vì route đó yêu cầu JWT staff). Frontend fetch endpoint này 1 lần khi kiosk sẵn sàng, cộng thêm 1 `setInterval` client-side cho đồng hồ chạy mỗi giây. Cả hai đều fail-open: lỗi/chưa load xong → fallback "FUWA AMS", không logo, không chặn màn hình chính.

**Tech Stack:** FastAPI + SQLAlchemy async (backend), React + Vitest/RTL (frontend) — không thêm dependency mới.

## Global Constraints

- Route mới `GET /api/kiosk/company-info` PHẢI dùng `Depends(get_kiosk_context)` (cookie `fuwa_kiosk_token`), không được dùng `require_role`/JWT — theo spec §1.
- Không có company row → trả `{"name": null, "logo_url": null}`, KHÔNG raise exception — khác với `settings_service.get_settings` hiện tại (đang crash 500 khi thiếu row); không sửa `get_settings` trong plan này.
- Frontend fetch company-info đúng 1 lần lúc mount (không đưa vào interval 5 giây poll cùng `recent-events`).
- Lỗi fetch company-info không được set `sessionError` hay chặn màn hình chính — chỉ fallback hiển thị.
- Đồng hồ cập nhật mỗi giây, định dạng `HH:MM:SS` + thứ/ngày tiếng Việt (`toLocaleTimeString('vi-VN')` / `toLocaleDateString('vi-VN', {weekday:'long', ...})`).

---

### Task 1: Backend — `GET /api/kiosk/company-info`

**Files:**
- Modify: `backend/app/services/kiosk_service.py`
- Modify: `backend/app/api/kiosk.py`
- Test: `backend/tests/test_kiosk.py`

**Interfaces:**
- Consumes: `Company` model (`app.models.company.Company`, fields `name: str`, `logo_url: str | None`), `get_kiosk_context` (`app.api.deps`, existing).
- Produces: `kiosk_service.get_company_info(db: AsyncSession) -> dict` — returns `{"name": str | None, "logo_url": str | None}`. Route `GET /api/kiosk/company-info` — consumed by Task 2's frontend `getCompanyInfo()`.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_kiosk.py` (after the last test in the file):

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_kiosk.py -v -k company_info`
Expected: FAIL — `test_company_info_route_requires_kiosk_cookie` fails with `404 != 401` (no `/api/kiosk/company-info` route registered yet); the other two fail the same way. Confirms the route doesn't exist yet, not a typo elsewhere.

- [ ] **Step 3: Add `get_company_info` to `backend/app/services/kiosk_service.py`**

Add `from app.models.company import Company` to the existing import block (alphabetical order among the `from app.models.*` lines — goes right after `from app.models.attendance_record import AttendanceRecord`):

```python
from app.models.attendance_record import AttendanceRecord
from app.models.company import Company
from app.models.department import Department
```

Append this function at the end of the file:

```python
async def get_company_info(db: AsyncSession) -> dict:
    result = (await db.execute(select(Company.name, Company.logo_url).limit(1))).first()
    if result is None:
        return {"name": None, "logo_url": None}
    return {"name": result.name, "logo_url": result.logo_url}
```

- [ ] **Step 4: Add the route to `backend/app/api/kiosk.py`**

Append at the end of the file (after the existing `manual_attendance` route, which is currently last in the file):

```python
@router.get("/company-info")
async def company_info(
    kiosk: KioskToken = Depends(get_kiosk_context),
    db: AsyncSession = Depends(get_db),
):
    info = await kiosk_service.get_company_info(db)
    return success_response(info)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_kiosk.py -v`
Expected: all tests in the file pass (existing + 3 new).

- [ ] **Step 6: Run the full backend suite**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all pass, no regressions (count = previous total + 3).

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/kiosk_service.py backend/app/api/kiosk.py backend/tests/test_kiosk.py
git commit -m "feat: add GET /api/kiosk/company-info (KIOSK-07)"
```

---

### Task 2: Frontend — Kiosk header (clock + company logo/name)

**Files:**
- Modify: `frontend/src/api/kiosk.js`
- Modify: `frontend/src/pages/Kiosk.jsx`
- Test: `frontend/src/pages/Kiosk.test.jsx`

**Interfaces:**
- Consumes: `GET /api/kiosk/company-info` (Task 1) via new `getCompanyInfo()` in `frontend/src/api/kiosk.js`.
- Produces: nothing consumed by later tasks (final task in this plan).

- [ ] **Step 1: Write the failing tests**

Modify `frontend/src/pages/Kiosk.test.jsx`:

Add `getCompanyInfo: vi.fn()` to the existing `vi.mock('../api/kiosk', ...)` factory (alongside the 5 already there):

```javascript
vi.mock('../api/kiosk', () => ({
  bootstrapKioskSession: vi.fn(),
  getRecentEvents: vi.fn(),
  searchKioskEmployees: vi.fn(),
  postVisitorLog: vi.fn(),
  postKioskManualAttendance: vi.fn(),
  getCompanyInfo: vi.fn(),
}));
```

Add `getCompanyInfo` to the existing import line:

```javascript
import {
  bootstrapKioskSession, getRecentEvents, searchKioskEmployees, postVisitorLog, postKioskManualAttendance, getCompanyInfo,
} from '../api/kiosk';
```

In the existing `beforeEach`, add a default resolved value right after the existing `getRecentEvents.mockResolvedValue([...])` call — every existing test calls `getCompanyInfo().then(...)` once Task 2's implementation lands, so without a default every pre-existing test would break on an unhandled `undefined.then`:

```javascript
    getCompanyInfo.mockResolvedValue({ name: 'Fuwa Co', logo_url: null });
```

Append 3 new tests to the `describe('Kiosk', ...)` block:

```javascript
  it('shows the company name and logo from company-info', async () => {
    getCompanyInfo.mockResolvedValue({ name: 'Fuwa Co', logo_url: '/uploads/logo.png' });
    render(<Kiosk />);
    expect(await screen.findByText('Fuwa Co')).toBeInTheDocument();
    expect(screen.getByAltText('Logo')).toHaveAttribute('src', '/uploads/logo.png');
  });

  it('falls back to "FUWA AMS" with no logo when company-info fails', async () => {
    getCompanyInfo.mockRejectedValue(new Error('network error'));
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');
    expect(screen.getByText('FUWA AMS')).toBeInTheDocument();
    expect(screen.queryByAltText('Logo')).not.toBeInTheDocument();
  });

  it('shows a live clock that updates every second', async () => {
    render(<Kiosk />);
    await screen.findByText('Nguyen Van A');
    const initial = screen.getByTestId('kiosk-clock').textContent;

    vi.advanceTimersByTime(1000);

    await waitFor(() => {
      expect(screen.getByTestId('kiosk-clock').textContent).not.toBe(initial);
    });
  });
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- --run Kiosk`
Expected: FAIL — the 3 new tests fail (`getByText('Fuwa Co')`/`getByAltText('Logo')`/`getByTestId('kiosk-clock')` not found, since `Kiosk.jsx` doesn't render any of this yet). The 5 pre-existing tests still PASS (the `getCompanyInfo.mockResolvedValue` default added in Step 1 prevents them from breaking even though the component doesn't call it yet).

- [ ] **Step 3: Add `getCompanyInfo` to `frontend/src/api/kiosk.js`**

Append at the end of the file:

```javascript
export async function getCompanyInfo() {
  const { data } = await kioskApi.get('/api/kiosk/company-info');
  return data.data;
}
```

- [ ] **Step 4: Wire company info + clock into `frontend/src/pages/Kiosk.jsx`**

Update the import line (top of file) to add `getCompanyInfo`:

```javascript
import {
  bootstrapKioskSession, getRecentEvents, searchKioskEmployees, postVisitorLog, postKioskManualAttendance, getCompanyInfo,
} from '../api/kiosk';
```

Add two new state variables, right after the existing `const [manualResult, setManualResult] = useState(null);` line:

```javascript
  const [companyInfo, setCompanyInfo] = useState(null);
  const [now, setNow] = useState(new Date());
```

Add two new `useEffect`s, right after the existing polling effect (the one with `const interval = setInterval(loadEvents, 5000);`):

```javascript
  useEffect(() => {
    if (!ready) return;
    getCompanyInfo().then(setCompanyInfo).catch(() => {});
  }, [ready]);

  useEffect(() => {
    const interval = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(interval);
  }, []);
```

Replace the header line:

```jsx
      <div className="text-2xl font-display font-extrabold text-primary mb-6">FUWA AMS — Kiosk</div>
```

with:

```jsx
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          {companyInfo?.logo_url && (
            <img src={companyInfo.logo_url} alt="Logo" className="w-10 h-10 rounded-full object-cover" />
          )}
          <div className="text-2xl font-display font-extrabold text-primary">
            {companyInfo?.name || 'FUWA AMS'}
          </div>
        </div>
        <div className="text-right" data-testid="kiosk-clock">
          <div className="text-lg font-semibold text-ink-600">{now.toLocaleTimeString('vi-VN')}</div>
          <div className="text-xs text-ink-400 capitalize">
            {now.toLocaleDateString('vi-VN', { weekday: 'long', day: '2-digit', month: '2-digit', year: 'numeric' })}
          </div>
        </div>
      </div>
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd frontend && npm test -- --run Kiosk`
Expected: all 8 tests pass (5 pre-existing + 3 new).

- [ ] **Step 6: Run the full frontend suite**

Run: `cd frontend && npm test -- --run`
Expected: all pass, no regressions, output pristine.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/api/kiosk.js frontend/src/pages/Kiosk.jsx frontend/src/pages/Kiosk.test.jsx
git commit -m "feat: add live clock + company name/logo to Kiosk header (KIOSK-05, KIOSK-07)"
```

---

After both tasks: dispatch a task review for each (per `superpowers:subagent-driven-development`), then a final whole-branch/whole-diff review covering: does the new `/api/kiosk/company-info` genuinely stay unauthenticated-by-JWT (only kiosk cookie) with no accidental route collision with `/api/settings`? Does the frontend truly never block the main kiosk screen (`sessionError`) on a company-info failure? Then `superpowers:finishing-a-development-branch`.

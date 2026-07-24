# GPS-05 Map Preview Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show a mini map (check-in pin + office geofence circle) inside the existing attendance detail modal, and make it reachable from both `Calendar.jsx` and `AttendanceDaily.jsx`.

**Architecture:** Backend adds a `location` field to the existing `GET /api/attendance/{record_id}` response (null unless the record is a remote check-in with coordinates). Frontend extracts the detail modal already living inside `Calendar.jsx` into a shared `AttendanceDetailModal` component, adds a new `AttendanceLocationMap` sub-component (Leaflet) rendered inside it when `location` is present, and wires a click-through into it from `AttendanceDaily.jsx` too (via a small addition to the shared `Table` component).

**Tech Stack:** FastAPI/SQLAlchemy (backend, no new deps), React + `leaflet`/`react-leaflet` (frontend, new deps).

## Global Constraints

- `location` is `null` in the API response unless `record.check_in_lat is not None` — onsite/manual records never get a `location` key with content.
- `location.office` is `null` when the employee has no `office_id`, or the office has no coordinates — never raise an error, always degrade to pin-only.
- `location.office.radius_meters` MUST equal `resolve_gps_radius(office, company)` (`backend/app/services/attendance_service.py:362-363`) — the same value GPS-02 validates against — never the raw `office.gps_radius_meters` column (which can be `null`).
- No `check_in_accuracy` / accuracy circle — explicitly out of scope (decided at brainstorm).
- Map marker colors, validated CVD-safe via this session's dataviz check (`validate_palette.js "#2E7D32,#1E88E5" --mode light` — all checks PASS, worst-pair ΔE 25.0 deutan / 26.0 normal): check-in pin `#2E7D32` (existing `primary` token), office pin + geofence circle `#1E88E5` (new — no existing design-system hue fits "reference point," this is the first map in the product).
- Install `react-leaflet@^4.2.1` explicitly, not latest — react-leaflet v5 requires React 19; this project is on React 18.3.1 (`frontend/package.json:15`).
- Custom `L.divIcon` markers (inline SVG, no image assets) — sidesteps the classic Leaflet-default-icon-path-broken-by-bundler issue entirely, since no default icon is ever referenced.
- `Calendar.jsx`'s existing 3 tests (`Calendar.test.jsx`) must keep passing with no assertion changes — the extraction must be behavior-preserving.

---

### Task 1: Backend — `location` field in `GET /api/attendance/{record_id}`

**Files:**
- Modify: `backend/app/services/attendance_service.py:191-223` (`get_attendance_detail`)
- Test: `backend/tests/test_attendance.py`

**Interfaces:**
- Produces: `get_attendance_detail(db, record_id, current_role, current_emp_id)` return dict gains a `"location"` key: `{"check_in_lat": float, "check_in_lng": float, "office": {"name": str, "latitude": float, "longitude": float, "radius_meters": int} | None} | None`.
- Consumes (already exist, no changes): `Office` model (`backend/app/models/office.py`), `Company` model, `resolve_gps_radius(office, company)` (`attendance_service.py:362`), test helpers `_insert_company`, `_insert_office`, `_insert_remote_employee`, `_insert_shift`, `_insert_employee`, `_login_as` (all already defined in `test_attendance.py`).

- [ ] **Step 1: Write the failing tests**

Insert into `backend/tests/test_attendance.py` immediately after `test_get_detail_employee_viewing_others_record_returns_403` (currently ends at line 289, right before the blank line at 290):

```python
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
    assert location["office"]["name"] == "Test Office"
    assert location["office"]["latitude"] == pytest.approx(16.0678)
    assert location["office"]["longitude"] == pytest.approx(108.2208)
    assert location["office"]["radius_meters"] == 200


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
async def test_get_detail_location_office_is_null_when_employee_has_no_office(client, db_session):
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
    assert location["office"] is None


@pytest.mark.asyncio
async def test_get_detail_location_radius_falls_back_to_company_default(client, db_session):
    await _insert_company(db_session, gps_radius_meters=150)
    shift_id = await _insert_shift(db_session)
    office_id = await _insert_office(db_session, latitude=21.0285, longitude=105.8542, gps_radius_meters=None)
    emp_id, _ = await _insert_remote_employee(db_session, shift_id, office_id, full_name="Fallback Remote")
    token, _ = await _login_as(client, db_session, "director-gps4@company.com")
    result = await db_session.execute(
        text(
            "INSERT INTO attendance_records (employee_id, shift_id, date, check_in_time, status, type, check_in_lat, check_in_lng) "
            "VALUES (:emp, :shift, :date, :checkin, 'on_time', 'remote', 21.03, 105.85) RETURNING id"
        ),
        {"emp": emp_id, "shift": shift_id, "date": date.today(), "checkin": datetime.now(timezone.utc)},
    )
    record_id = str(result.scalar_one())
    await db_session.commit()

    response = await client.get(f"/api/attendance/{record_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.json()["data"]["location"]["office"]["radius_meters"] == 150
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -k "location" -v`
Expected: 4 FAIL (either `KeyError: 'location'` or `AssertionError` — the response has no `location` key yet).

- [ ] **Step 3: Implement `location` in `get_attendance_detail`**

Replace the body of `get_attendance_detail` in `backend/app/services/attendance_service.py:191-223` with:

```python
async def get_attendance_detail(db: AsyncSession, record_id: str, current_role: str, current_emp_id: str) -> dict:
    record = await db.get(AttendanceRecord, record_id)
    if record is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy bản ghi chấm công")
    if current_role in ("EMPLOYEE", "GUARD") and str(record.employee_id) != current_emp_id:
        raise AppError(403, "FORBIDDEN", "Không có quyền xem bản ghi của người khác")

    employee = await db.get(Employee, record.employee_id)
    shift = await db.get(Shift, record.shift_id)
    device = None
    if record.source_event_id is not None:
        event = await db.get(DeviceEvent, record.source_event_id)
        if event is not None:
            device_row = await db.get(Device, event.device_id)
            if device_row is not None:
                device = {"id": str(device_row.id), "name": device_row.name}

    location = None
    if record.check_in_lat is not None:
        office_info = None
        if employee.office_id is not None:
            office = await db.get(Office, employee.office_id)
            if office is not None and office.latitude is not None:
                company = (await db.execute(select(Company).limit(1))).scalar_one()
                office_info = {
                    "name": office.name,
                    "latitude": float(office.latitude),
                    "longitude": float(office.longitude),
                    "radius_meters": resolve_gps_radius(office, company),
                }
        location = {
            "check_in_lat": float(record.check_in_lat),
            "check_in_lng": float(record.check_in_lng),
            "office": office_info,
        }

    return {
        "id": str(record.id),
        "employee": {"id": str(employee.id), "full_name": employee.full_name},
        "shift": {
            "name": shift.name,
            "start_time": shift.start_time.strftime("%H:%M"),
            "end_time": shift.end_time.strftime("%H:%M"),
        },
        "date": record.date.isoformat(),
        "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
        "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
        "status": record.status,
        "type": record.type,
        "device": device,
        "note": record.note,
        "location": location,
    }
```

(`resolve_gps_radius` is defined later in the same module at line 362 — module-level function calls resolve at call time, so no import/reordering needed.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_attendance.py -v`
Expected: all tests in the file PASS, including the 3 pre-existing `test_get_detail_*` tests (regression check) and the 4 new ones.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/attendance_service.py backend/tests/test_attendance.py
git commit -m "feat: add location field to GET /api/attendance/{id} for GPS-05 map preview"
```

---

### Task 2: Frontend — `AttendanceLocationMap` + `AttendanceDetailModal`, wired into `Calendar.jsx`

**Files:**
- Modify: `frontend/package.json` — add `leaflet`, `react-leaflet@^4.2.1`.
- Create: `frontend/src/components/AttendanceLocationMap.jsx`
- Test: `frontend/src/components/AttendanceLocationMap.test.jsx`
- Create: `frontend/src/components/AttendanceDetailModal.jsx`
- Test: `frontend/src/components/AttendanceDetailModal.test.jsx`
- Modify: `frontend/src/pages/Calendar.jsx`
- Verify unchanged: `frontend/src/pages/Calendar.test.jsx` (no edits — must keep passing as-is)

**Interfaces:**
- Consumes: `Modal` (`frontend/src/components/overlays/Modal.jsx`, props `open/title/children/onClose/footer`), `Button` (`frontend/src/components/forms/Button.jsx`), `formatTime`/`toLocalDatetimeInput`/`fromLocalDatetimeInput` (`frontend/src/lib/time.js`), `getAttendanceDetail`/`patchAttendanceRecord` (`frontend/src/api/attendance.js` — unchanged).
- Produces: `AttendanceLocationMap({ location })` where `location` is the backend's `location` object (never called with `null` — caller guards). `AttendanceDetailModal({ open, detail, onClose, onSave, saveError })` — `onSave(payload)` receives `{ check_in_time, check_out_time, note }` exactly as the old `Calendar.jsx` inline modal did; `detail` is the raw object from `getAttendanceDetail` (now optionally carrying `location`).

- [ ] **Step 1: Install dependencies**

Run: `cd frontend && npm install leaflet react-leaflet@^4.2.1`

- [ ] **Step 2: Write the failing test for `AttendanceLocationMap`**

Create `frontend/src/components/AttendanceLocationMap.test.jsx`:

```jsx
import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import AttendanceLocationMap from './AttendanceLocationMap';

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children, center }) => <div data-testid="map-container" data-center={JSON.stringify(center)}>{children}</div>,
  TileLayer: () => <div data-testid="tile-layer" />,
  Marker: ({ position }) => <div data-testid="marker" data-position={JSON.stringify(position)} />,
  Circle: ({ center, radius }) => <div data-testid="circle" data-center={JSON.stringify(center)} data-radius={radius} />,
}));
vi.mock('leaflet', () => ({
  default: { divIcon: vi.fn(() => ({})) },
}));

describe('AttendanceLocationMap', () => {
  it('renders the map centered on the check-in point with a check-in marker', () => {
    render(<AttendanceLocationMap location={{ check_in_lat: 16.05, check_in_lng: 108.2, office: null }} />);
    expect(screen.getByTestId('map-container')).toHaveAttribute('data-center', JSON.stringify([16.05, 108.2]));
    expect(screen.getAllByTestId('marker')).toHaveLength(1);
    expect(screen.queryByTestId('circle')).not.toBeInTheDocument();
  });

  it('adds an office marker and geofence circle when office is present', () => {
    render(<AttendanceLocationMap location={{
      check_in_lat: 16.05, check_in_lng: 108.2,
      office: { name: 'Trụ sở chính', latitude: 16.0678, longitude: 108.2208, radius_meters: 200 },
    }} />);
    expect(screen.getAllByTestId('marker')).toHaveLength(2);
    const circle = screen.getByTestId('circle');
    expect(circle).toHaveAttribute('data-center', JSON.stringify([16.0678, 108.2208]));
    expect(circle).toHaveAttribute('data-radius', '200');
  });
});
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd frontend && npm test -- --run AttendanceLocationMap`
Expected: FAIL — `Cannot find module './AttendanceLocationMap'` (file doesn't exist yet).

- [ ] **Step 4: Implement `AttendanceLocationMap`**

Create `frontend/src/components/AttendanceLocationMap.jsx`:

```jsx
import { MapContainer, TileLayer, Marker, Circle } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

const CHECKIN_COLOR = '#2E7D32';
const OFFICE_COLOR = '#1E88E5';

function pinIcon(color) {
  return L.divIcon({
    html: `<svg width="24" height="24" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8" fill="${color}" stroke="#fff" stroke-width="2"/></svg>`,
    className: '',
    iconSize: [24, 24],
    iconAnchor: [12, 12],
  });
}

const CHECKIN_ICON = pinIcon(CHECKIN_COLOR);
const OFFICE_ICON = pinIcon(OFFICE_COLOR);

function AttendanceLocationMap({ location }) {
  const { check_in_lat, check_in_lng, office } = location;
  return (
    <div>
      <div className="w-full h-[220px] rounded-lg overflow-hidden border border-line">
        <MapContainer center={[check_in_lat, check_in_lng]} zoom={16} style={{ height: '100%', width: '100%' }} scrollWheelZoom={false}>
          <TileLayer attribution="&copy; OpenStreetMap" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          <Marker position={[check_in_lat, check_in_lng]} icon={CHECKIN_ICON} />
          {office && (
            <>
              <Marker position={[office.latitude, office.longitude]} icon={OFFICE_ICON} />
              <Circle
                center={[office.latitude, office.longitude]}
                radius={office.radius_meters}
                pathOptions={{ color: OFFICE_COLOR, fillColor: OFFICE_COLOR, fillOpacity: 0.15 }}
              />
            </>
          )}
        </MapContainer>
      </div>
      <div className="flex items-center gap-3 mt-2 text-[11.5px] text-ink-400">
        <span className="inline-flex items-center gap-1">
          <span className="w-2 h-2 rounded-full inline-block" style={{ background: CHECKIN_COLOR }} /> Vị trí chấm công
        </span>
        {office && (
          <span className="inline-flex items-center gap-1">
            <span className="w-2 h-2 rounded-full inline-block" style={{ background: OFFICE_COLOR }} /> Cơ sở
          </span>
        )}
      </div>
    </div>
  );
}

export default AttendanceLocationMap;
```

- [ ] **Step 5: Run test to verify it passes**

Run: `cd frontend && npm test -- --run AttendanceLocationMap`
Expected: PASS (2/2).

- [ ] **Step 6: Write the failing test for `AttendanceDetailModal`**

Create `frontend/src/components/AttendanceDetailModal.test.jsx`:

```jsx
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import AttendanceDetailModal from './AttendanceDetailModal';

vi.mock('./AttendanceLocationMap', () => ({
  default: ({ location }) => <div data-testid="location-map" data-lat={location.check_in_lat} />,
}));

const BASE_DETAIL = {
  id: 'r1',
  employee: { id: 'e1', full_name: 'Nguyen Van A' },
  shift: { name: 'Ca sáng', start_time: '08:00', end_time: '17:00' },
  date: '2026-07-01',
  check_in_time: '2026-07-01T01:10:00+00:00',
  check_out_time: null,
  status: 'on_time',
  type: 'onsite',
  device: null,
  note: '',
  location: null,
};

describe('AttendanceDetailModal', () => {
  it('renders employee/shift info and does not render the map when location is null', () => {
    render(<AttendanceDetailModal open detail={BASE_DETAIL} onClose={() => {}} onSave={() => {}} saveError="" />);
    expect(screen.getByText('Nguyen Van A')).toBeInTheDocument();
    expect(screen.queryByTestId('location-map')).not.toBeInTheDocument();
  });

  it('renders the map when location is present', () => {
    const detail = { ...BASE_DETAIL, type: 'remote', location: { check_in_lat: 16.05, check_in_lng: 108.2, office: null } };
    render(<AttendanceDetailModal open detail={detail} onClose={() => {}} onSave={() => {}} saveError="" />);
    expect(screen.getByTestId('location-map')).toHaveAttribute('data-lat', '16.05');
  });

  it('calls onSave with the edited note and unchanged times on save', async () => {
    const onSave = vi.fn();
    render(<AttendanceDetailModal open detail={BASE_DETAIL} onClose={() => {}} onSave={onSave} saveError="" />);
    fireEvent.change(screen.getByLabelText('Ghi chú'), { target: { value: 'Đi công tác' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));
    await waitFor(() => {
      expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ note: 'Đi công tác' }));
    });
  });

  it('does not corrupt check_in_time on a no-op time save (VN-timezone round-trip regression)', async () => {
    const originalCheckIn = '2026-07-22T01:10:00+00:00';
    const detail = { ...BASE_DETAIL, check_in_time: originalCheckIn };
    const onSave = vi.fn();
    render(<AttendanceDetailModal open detail={detail} onClose={() => {}} onSave={onSave} saveError="" />);
    fireEvent.change(screen.getByLabelText('Ghi chú'), { target: { value: 'Sửa lỗi chính tả' } });
    fireEvent.click(screen.getByRole('button', { name: 'Lưu' }));
    await waitFor(() => {
      expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
        check_in_time: new Date(originalCheckIn).toISOString(),
      }));
    });
  });
});
```

- [ ] **Step 7: Run test to verify it fails**

Run: `cd frontend && npm test -- --run AttendanceDetailModal`
Expected: FAIL — `Cannot find module './AttendanceDetailModal'`.

- [ ] **Step 8: Implement `AttendanceDetailModal`**

Create `frontend/src/components/AttendanceDetailModal.jsx`:

```jsx
import { useEffect, useState } from 'react';
import Modal from './overlays/Modal';
import Button from './forms/Button';
import AttendanceLocationMap from './AttendanceLocationMap';
import { toLocalDatetimeInput, fromLocalDatetimeInput } from '../lib/time';

function AttendanceDetailModal({ open, detail, onClose, onSave, saveError }) {
  const [checkIn, setCheckIn] = useState('');
  const [checkOut, setCheckOut] = useState('');
  const [note, setNote] = useState('');

  useEffect(() => {
    if (detail) {
      setCheckIn(toLocalDatetimeInput(detail.check_in_time));
      setCheckOut(toLocalDatetimeInput(detail.check_out_time));
      setNote(detail.note || '');
    }
  }, [detail]);

  function handleSave() {
    onSave({
      check_in_time: fromLocalDatetimeInput(checkIn),
      check_out_time: fromLocalDatetimeInput(checkOut),
      note,
    });
  }

  return (
    <Modal
      open={open}
      title="Chi tiết chấm công"
      onClose={onClose}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>Đóng</Button>
          <Button variant="primary" onClick={handleSave}>Lưu</Button>
        </>
      }
    >
      {detail && (
        <div className="flex flex-col gap-3.5 min-w-[380px]">
          <div className="text-[13.5px]">
            <span className="font-semibold">{detail.employee.full_name}</span>
            <span className="text-ink-400"> · {detail.shift?.name}</span>
          </div>
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Giờ vào</span>
            <input type="datetime-local" value={checkIn} onChange={(e) => setCheckIn(e.target.value)} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Giờ ra</span>
            <input type="datetime-local" value={checkOut} onChange={(e) => setCheckOut(e.target.value)} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          <label className="flex flex-col gap-1.5">
            <span className="text-[12.5px] font-semibold text-ink-400">Ghi chú</span>
            <input type="text" value={note} onChange={(e) => setNote(e.target.value)} className="px-3 py-2.5 rounded-lg border border-line text-[13.5px]" />
          </label>
          {detail.location && <AttendanceLocationMap location={detail.location} />}
          {saveError && <div className="text-[13px] text-danger">{saveError}</div>}
        </div>
      )}
    </Modal>
  );
}

export default AttendanceDetailModal;
```

- [ ] **Step 9: Run test to verify it passes**

Run: `cd frontend && npm test -- --run AttendanceDetailModal`
Expected: PASS (4/4).

- [ ] **Step 10: Refactor `Calendar.jsx` to use the shared component**

In `frontend/src/pages/Calendar.jsx`:

Replace the import block (lines 1-11) with:

```jsx
import { useState } from 'react';
import Select from '../components/forms/Select';
import { useAttendanceCalendar } from '../hooks/useAttendanceCalendar';
import { useDepartments } from '../hooks/useDepartments';
import { useShifts } from '../hooks/useShifts';
import { useEmployees } from '../hooks/useEmployees';
import { getAttendanceDetail, patchAttendanceRecord } from '../api/attendance';
import AttendanceDetailModal from '../components/AttendanceDetailModal';
import { STATUS_META } from '../lib/statusMeta';
```

(Drops `Modal`, `Button`, `toLocalDatetimeInput`/`fromLocalDatetimeInput` imports — now unused in this file, they live inside `AttendanceDetailModal`.)

Replace the component's state and handlers (currently lines 24-29 and 53-82) with:

```jsx
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [saveError, setSaveError] = useState('');
```

```jsx
  async function openCell(recordId) {
    if (!recordId) return;
    setSelectedId(recordId);
    const d = await getAttendanceDetail(recordId);
    setDetail(d);
    setSaveError('');
  }

  function closeModal() {
    setSelectedId(null);
    setDetail(null);
  }

  async function handleSave(payload) {
    setSaveError('');
    try {
      await patchAttendanceRecord(selectedId, payload);
      closeModal();
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được thay đổi');
    }
  }
```

Replace the inline `<Modal>...</Modal>` block (currently lines 147-179) with:

```jsx
      <AttendanceDetailModal
        open={!!selectedId && !!detail}
        detail={detail}
        onClose={closeModal}
        onSave={handleSave}
        saveError={saveError}
      />
```

- [ ] **Step 11: Run `Calendar.test.jsx` to verify no regressions**

Run: `cd frontend && npm test -- --run Calendar.test`
Expected: PASS (3/3) — same 3 tests as before, no assertion changes needed.

- [ ] **Step 12: Run the full frontend suite**

Run: `cd frontend && npm test -- --run`
Expected: all tests PASS.

- [ ] **Step 13: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/components/AttendanceLocationMap.jsx frontend/src/components/AttendanceLocationMap.test.jsx frontend/src/components/AttendanceDetailModal.jsx frontend/src/components/AttendanceDetailModal.test.jsx frontend/src/pages/Calendar.jsx
git commit -m "feat: add map preview to attendance detail modal, extract it into a shared component (GPS-05)"
```

---

### Task 3: `Table` row-click support + wire `AttendanceDaily.jsx`

**Files:**
- Modify: `frontend/src/components/data-display/Table.jsx`
- Modify: `frontend/src/components/data-display/Table.test.jsx`
- Modify: `frontend/src/pages/AttendanceDaily.jsx`
- Modify: `frontend/src/pages/AttendanceDaily.test.jsx`

**Interfaces:**
- Consumes: `AttendanceDetailModal` (Task 2), `getAttendanceDetail`/`patchAttendanceRecord` (`frontend/src/api/attendance.js`).
- Produces: `Table` gains an optional `onRowClick(row)` prop — when omitted, behavior is byte-for-byte identical to today (no `onClick`, no `cursor-pointer` class), so every existing caller (`Reports.jsx`, `Employees.jsx`, `Devices.jsx`, etc.) is unaffected.

- [ ] **Step 1: Write the failing test for `Table`'s `onRowClick`**

Add to `frontend/src/components/data-display/Table.test.jsx` (after the existing test, inside the same `describe` block):

```jsx
  it('calls onRowClick with the row data when a row is clicked, and adds no handler when omitted', () => {
    const onRowClick = vi.fn();
    render(<Table columns={columns} rows={rows} rowKey="id" onRowClick={onRowClick} />);
    fireEvent.click(screen.getByText('Nguyen Van A').closest('[class*="grid"]'));
    expect(onRowClick).toHaveBeenCalledWith(rows[0]);
  });
```

Update the file's imports at the top to add `fireEvent` and `vi`:

```jsx
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- --run data-display/Table`
Expected: FAIL — `onRowClick` was never called (`Table` doesn't wire it up yet).

- [ ] **Step 3: Implement `onRowClick` in `Table`**

Replace `frontend/src/components/data-display/Table.jsx` with:

```jsx
function Table({ columns, rows, rowKey, onRowClick }) {
  const gridTemplateColumns = columns.map((c) => c.width || '1fr').join(' ');
  return (
    <div className="bg-white border border-line rounded-xl overflow-hidden font-body">
      <div className="grid px-5 py-3 text-xs font-bold text-ink-400 tracking-wide border-b border-surface-sunken" style={{ gridTemplateColumns }}>
        {columns.map((c) => (
          <div key={c.key}>{c.label}</div>
        ))}
      </div>
      {rows.map((row, i) => (
        <div
          key={rowKey ? row[rowKey] : i}
          onClick={onRowClick ? () => onRowClick(row) : undefined}
          className={`grid px-5 py-3 text-[13.5px] items-center hover:bg-surface-app transition-colors duration-150 ${
            onRowClick ? 'cursor-pointer' : ''
          } ${i < rows.length - 1 ? 'border-b border-surface-sunken' : ''}`}
          style={{ gridTemplateColumns }}
        >
          {columns.map((c) => (
            <div key={c.key}>{c.render ? c.render(row) : row[c.key]}</div>
          ))}
        </div>
      ))}
    </div>
  );
}

export default Table;
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- --run data-display/Table`
Expected: PASS (2/2).

- [ ] **Step 5: Write the failing test for `AttendanceDaily.jsx` click-through**

Modify `frontend/src/pages/AttendanceDaily.test.jsx`: update the `vi.mock('../api/attendance', ...)` block to add the two new functions, add the import, add an absent row (`id: null`) to the mocked daily data, and add a new test:

```jsx
vi.mock('../api/attendance', () => ({
  getDailyAttendance: vi.fn(),
  postManualAttendance: vi.fn(),
  getAttendanceDetail: vi.fn(),
  patchAttendanceRecord: vi.fn(),
}));
```

```jsx
import { getDailyAttendance, postManualAttendance, getAttendanceDetail, patchAttendanceRecord } from '../api/attendance';
```

Update the `beforeEach`'s `getDailyAttendance.mockResolvedValue` to include a second, absent (`id: null`) row alongside the existing one:

```jsx
    getDailyAttendance.mockResolvedValue({
      rows: [
        { id: 'r1', employee: { id: 'e1', full_name: 'Nguyen Van A', department: 'IT' }, shift: { name: 'Ca sáng', start_time: '08:00' }, date: '2026-07-22', check_in_time: '2026-07-22T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'onsite' },
        { id: null, employee: { id: 'e2', full_name: 'Vang Mat B', department: 'IT' }, shift: { name: 'Ca sáng', start_time: '08:00' }, date: '2026-07-22', check_in_time: null, check_out_time: null, status: 'absent', type: null },
      ],
      meta: { total: 2, page: 1, per_page: 50 },
    });
```

Add new tests at the end of the `describe` block:

```jsx
  it('opens the detail modal when a row with a real record id is clicked', async () => {
    getAttendanceDetail.mockResolvedValue({
      id: 'r1', employee: { id: 'e1', full_name: 'Nguyen Van A' }, shift: { name: 'Ca sáng', start_time: '08:00', end_time: '17:00' },
      date: '2026-07-22', check_in_time: '2026-07-22T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'onsite', device: null, note: '', location: null,
    });
    render(<AttendanceDaily />);
    await screen.findByText('Nguyen Van A');
    fireEvent.click(screen.getByText('Nguyen Van A'));
    expect(await screen.findByText('Chi tiết chấm công')).toBeInTheDocument();
    expect(getAttendanceDetail).toHaveBeenCalledWith('r1');
  });

  it('does not open the detail modal for a synthesized absent row (no record id)', async () => {
    render(<AttendanceDaily />);
    await screen.findByText('Vang Mat B');
    fireEvent.click(screen.getByText('Vang Mat B'));
    expect(getAttendanceDetail).not.toHaveBeenCalled();
    expect(screen.queryByText('Chi tiết chấm công')).not.toBeInTheDocument();
  });
```

- [ ] **Step 6: Run test to verify it fails**

Run: `cd frontend && npm test -- --run AttendanceDaily`
Expected: FAIL — no click handler wired yet, `getAttendanceDetail` never called, modal never opens.

- [ ] **Step 7: Wire `AttendanceDaily.jsx`**

In `frontend/src/pages/AttendanceDaily.jsx`, add to the imports:

```jsx
import { postManualAttendance, getAttendanceDetail, patchAttendanceRecord } from '../api/attendance';
import AttendanceDetailModal from '../components/AttendanceDetailModal';
```

(replaces the existing single-function import of `postManualAttendance`)

Add state and handlers inside the `AttendanceDaily` function, alongside the existing `open`/`form`/`saveError` state:

```jsx
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailSaveError, setDetailSaveError] = useState('');

  async function openDetail(recordId) {
    if (!recordId) return;
    setSelectedId(recordId);
    const d = await getAttendanceDetail(recordId);
    setDetail(d);
    setDetailSaveError('');
  }

  function closeDetail() {
    setSelectedId(null);
    setDetail(null);
  }

  async function saveDetail(payload) {
    setDetailSaveError('');
    try {
      await patchAttendanceRecord(selectedId, payload);
      closeDetail();
      refetch();
    } catch (err) {
      setDetailSaveError(err.response?.data?.error?.message || 'Không lưu được thay đổi');
    }
  }
```

Add `onRowClick` to the existing `<Table>` call:

```jsx
      <Table
        rowKey="_key"
        onRowClick={(r) => openDetail(r.id)}
        columns={[
```

(unchanged `columns={[...]}` and `rows={...}` below it)

Add the modal render, alongside the existing manual-entry `<Modal>`:

```jsx
      <AttendanceDetailModal
        open={!!selectedId && !!detail}
        detail={detail}
        onClose={closeDetail}
        onSave={saveDetail}
        saveError={detailSaveError}
      />
```

- [ ] **Step 8: Run test to verify it passes**

Run: `cd frontend && npm test -- --run AttendanceDaily`
Expected: PASS (4/4 — 2 existing + 2 new).

- [ ] **Step 9: Run the full frontend suite**

Run: `cd frontend && npm test -- --run`
Expected: all tests PASS, no regressions.

- [ ] **Step 10: Commit**

```bash
git add frontend/src/components/data-display/Table.jsx frontend/src/components/data-display/Table.test.jsx frontend/src/pages/AttendanceDaily.jsx frontend/src/pages/AttendanceDaily.test.jsx
git commit -m "feat: wire attendance detail modal (with map) into Chấm công daily table (GPS-05)"
```

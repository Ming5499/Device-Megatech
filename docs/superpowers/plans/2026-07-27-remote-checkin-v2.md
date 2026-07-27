# Remote Check-in v2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Extend remote (GPS) check-in so out-of-range attempts are recorded (not rejected) for HR review, add mandatory selfie capture, store check-out GPS, and support multiple valid check-in locations (any active office + HR-approved extra locations) with safe employee self-registration.

**Architecture:** Backend: FastAPI async (SQLAlchemy 2.0, Alembic raw-SQL migration matching `docs/fuwa_ams_erd.sql`). New table `checkin_locations` (approval-gated) UNIONed with active `offices` at match time. `attendance_records` gains check-out GPS columns, a `review_status` column, and two photo URL columns. `POST /api/attendance/remote-checkin` becomes `multipart/form-data` (selfie required). Frontend: React + Vitest/RTL, new admin tab under Organization for location approval, camera-capture step added to the existing `RemoteCheckin.jsx` self-service page.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy 2.0 async, Alembic, Pillow (reused via `upload_service`), pytest + pytest-asyncio + httpx; React, Vitest + RTL, axios.

## Global Constraints

- Migrations execute raw SQL matching `docs/fuwa_ams_erd.sql` exactly (per repo convention) — the ERD file is updated in the same task as the migration, never after.
- No placeholder code, no TODO comments, no stubbed business logic — every task ships working, tested code (per `docs/PLAN.md`'s standing constraint, still in force).
- Selfie is mandatory for **every** remote check-in and check-out call, no skip option (spec decision, 2026-07-27).
- Self-registered `checkin_locations` rows start `approval_status='pending'` and do **not** count toward distance-matching until HR sets `approval_status='approved'` (spec §2 — this is the exact bug found in the reference Odoo system, do not regress it).
- No per-location radius override — every location (office or `checkin_locations` row) uses the single `company.gps_radius_meters` (spec decision, 2026-07-27).
- `employee.office_id` is no longer a precondition for remote check-in (spec §2.1) — do not reintroduce `OFFICE_NOT_ASSIGNED`/`OFFICE_NO_COORDINATES` checks.
- Source of truth for every requirement below: `docs/superpowers/specs/2026-07-27-remote-checkin-v2-design.md`.

---

# Task 1: ERD + migration 0007 + models (`checkin_locations` table, `attendance_records` new columns)

**Files:**
- Modify: `docs/fuwa_ams_erd.sql` — add section 11 `CHECKIN_LOCATIONS`, extend section 10 `ATTENDANCE_RECORDS`, renumber sections 11–19 to 12–20
- Create: `backend/migrations/versions/0007_remote_checkin_v2.py`
- Create: `backend/app/models/checkin_location.py`
- Modify: `backend/app/models/attendance_record.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `docs/decisions.md` — log the multi-location/soft-fail-review/selfie decision (Step 9)
- Test: `backend/tests/test_remote_checkin_v2_migration.py`

**Interfaces:**
- Produces: `app.models.checkin_location.CheckinLocation` ORM class — `id, name, address, latitude, longitude, approval_status, created_by, created_at`
- Produces: `AttendanceRecord` gains `check_out_lat, check_out_lng, check_out_accuracy, review_status, check_in_photo_url, check_out_photo_url`

- [ ] **Step 1: Extend `docs/fuwa_ams_erd.sql` section 10 (ATTENDANCE_RECORDS)**

Find the `CREATE TABLE attendance_records (...)` block (starts at the line `CREATE TABLE attendance_records (`). Add 6 new columns right after `check_in_accuracy` and 2 new constraints right after `chk_attendance_gps`:

```sql
CREATE TABLE attendance_records (
    id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id         UUID         NOT NULL REFERENCES employees(id)     ON DELETE RESTRICT,
    shift_id            UUID         NOT NULL REFERENCES shifts(id)        ON DELETE RESTRICT,
    date                DATE         NOT NULL,
    check_in_time       TIMESTAMPTZ,
    check_out_time      TIMESTAMPTZ,
    status              VARCHAR(20)  NOT NULL DEFAULT 'absent',
    type                VARCHAR(20)  NOT NULL,
    check_in_lat        DECIMAL(10,8),
    check_in_lng        DECIMAL(11,8),
    check_in_accuracy   DECIMAL(8,2),
    check_out_lat        DECIMAL(10,8),
    check_out_lng        DECIMAL(11,8),
    check_out_accuracy   DECIMAL(8,2),
    review_status        VARCHAR(20),
    check_in_photo_url   TEXT,
    check_out_photo_url  TEXT,
    source_event_id     UUID         REFERENCES device_events(id) ON DELETE SET NULL,
    note                TEXT,
    created_by          UUID         REFERENCES employees(id) ON DELETE SET NULL,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    -- Core business constraint: 1 NV / 1 ca / 1 ngày
    CONSTRAINT uq_attendance_per_shift_day UNIQUE (employee_id, shift_id, date),

    CONSTRAINT chk_attendance_status CHECK (
        status IN ('on_time', 'late', 'absent', 'incomplete')
    ),
    CONSTRAINT chk_attendance_type CHECK (
        type IN ('onsite', 'remote', 'manual')
    ),
    CONSTRAINT chk_attendance_times CHECK (
        check_in_time IS NULL
        OR check_out_time IS NULL
        OR check_out_time > check_in_time
    ),
    CONSTRAINT chk_attendance_gps CHECK (
        (check_in_lat IS NULL) = (check_in_lng IS NULL)
    ),
    CONSTRAINT chk_attendance_gps_out CHECK (
        (check_out_lat IS NULL) = (check_out_lng IS NULL)
    ),
    CONSTRAINT chk_attendance_review_status CHECK (
        review_status IS NULL OR review_status IN ('pending', 'approved', 'rejected')
    )
);

COMMENT ON TABLE  attendance_records              IS 'Kết quả chấm công cuối cùng. Nguồn dữ liệu chính cho báo cáo.';
COMMENT ON COLUMN attendance_records.shift_id     IS 'Snapshot ca tại thời điểm chấm. Không thay đổi khi ca bị sửa sau.';
COMMENT ON COLUMN attendance_records.status       IS 'on_time: đúng giờ | late: muộn | absent: vắng | incomplete: có vào chưa có ra';
COMMENT ON COLUMN attendance_records.type         IS 'onsite: qua thiết bị | remote: GPS | manual: HR nhập tay';
COMMENT ON COLUMN attendance_records.source_event_id IS 'device_event gốc nếu từ thiết bị. NULL nếu remote hoặc manual.';
COMMENT ON COLUMN attendance_records.created_by   IS 'NULL = từ thiết bị hoặc GPS. UUID = HR/Director nhập tay.';
COMMENT ON COLUMN attendance_records.check_in_accuracy IS 'Độ chính xác GPS (mét). Chỉ có khi type=remote.';
COMMENT ON COLUMN attendance_records.review_status IS 'Chỉ dùng khi type=remote. NULL cho onsite/manual. pending = ngoài bán kính mọi địa điểm hợp lệ ở lần vào HOẶC ra, chờ HR duyệt qua PATCH /api/attendance/{id}/review. approved = trong bán kính cả 2 lần (hoặc HR duyệt tay). rejected = HR từ chối tay (thêm 2026-07-27, xem docs/decisions.md).';
COMMENT ON COLUMN attendance_records.check_in_photo_url  IS 'Selfie bắt buộc lúc remote check-in. NULL cho onsite/manual.';
COMMENT ON COLUMN attendance_records.check_out_photo_url IS 'Selfie bắt buộc lúc remote check-out. NULL cho onsite/manual.';
```

- [ ] **Step 2: Insert new section 11 (CHECKIN_LOCATIONS) and renumber sections 11–19 to 12–20**

Insert this new section right before the `-- 11. KIOSK_TOKENS` header block:

```sql
-- =============================================================================
-- 11. CHECKIN_LOCATIONS  (added 2026-07-27, xem docs/decisions.md)
--  Địa điểm hợp lệ bổ sung cho remote check-in, ngoài các offices đang active.
--  approval_status='pending' KHÔNG được tính vào bán kính hợp lệ cho tới khi
--  HR duyệt qua PATCH /api/checkin-locations/{id} -- tránh lặp lại lỗi bảo mật
--  đã phát hiện ở hệ thống tham khảo (docs/zkteco/ATTENDANCE_SUITE_REVIEW.md
--  mục 4.3: tự đăng ký có hiệu lực ngay lập tức cho toàn công ty).
-- =============================================================================

CREATE TABLE checkin_locations (
    id               UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    name             VARCHAR(255) NOT NULL,
    address          TEXT,
    latitude         DECIMAL(10,8) NOT NULL,
    longitude        DECIMAL(11,8) NOT NULL,
    approval_status  VARCHAR(20)  NOT NULL DEFAULT 'pending',
    created_by       UUID         REFERENCES employees(id) ON DELETE SET NULL,
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_checkin_locations_approval_status CHECK (
        approval_status IN ('pending', 'approved', 'rejected')
    )
);

COMMENT ON TABLE  checkin_locations              IS 'Địa điểm hợp lệ bổ sung (văn phòng khác hoặc khách hàng) cho remote check-in. Dùng chung company.gps_radius_meters, không có bán kính riêng.';
COMMENT ON COLUMN checkin_locations.created_by    IS 'NULL nếu HR/Director tạo tay (auto approved). UUID nếu nhân viên tự đăng ký (mặc định pending).';
COMMENT ON COLUMN checkin_locations.approval_status IS 'pending: chờ duyệt, chưa tính vào bán kính hợp lệ | approved: HR đã duyệt, tính vào bán kính | rejected: HR từ chối.';

```

Then rename each of these 9 header lines (renumber, text-only, no content change):

| Từ | Thành |
|---|---|
| `-- 11. KIOSK_TOKENS` | `-- 12. KIOSK_TOKENS` |
| `-- 12. VISITOR_LOGS  (added 2026-07-18, xem docs/decisions.md gap #2)` | `-- 13. VISITOR_LOGS  (added 2026-07-18, xem docs/decisions.md gap #2)` |
| `-- 13. REFRESH_TOKENS` | `-- 14. REFRESH_TOKENS` |
| `-- 14. AUDIT_LOGS` | `-- 15. AUDIT_LOGS` |
| `-- 15. INDEXES` | `-- 16. INDEXES` |
| `-- 16. TRIGGERS — auto-update updated_at` | `-- 17. TRIGGERS — auto-update updated_at` |
| `-- 17. SECURITY — Revoke quyền nguy hiểm trên audit_logs` | `-- 18. SECURITY — Revoke quyền nguy hiểm trên audit_logs` |
| `-- 18. SEED DATA — Dữ liệu ban đầu cho installation mới` | `-- 19. SEED DATA — Dữ liệu ban đầu cho installation mới` |
| `-- 19. VALIDATION QUERIES — Chạy sau khi tạo schema để kiểm tra` | `-- 20. VALIDATION QUERIES — Chạy sau khi tạo schema để kiểm tra` |

- [ ] **Step 3: Write `backend/migrations/versions/0007_remote_checkin_v2.py`**

```python
"""remote check-in v2: attendance_records GPS/review/photo columns + checkin_locations

Revision ID: 0007
Revises: 0006
Create Date: 2026-07-27

"""
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE attendance_records
            ADD COLUMN check_out_lat       DECIMAL(10,8),
            ADD COLUMN check_out_lng       DECIMAL(11,8),
            ADD COLUMN check_out_accuracy  DECIMAL(8,2),
            ADD COLUMN review_status       VARCHAR(20),
            ADD COLUMN check_in_photo_url  TEXT,
            ADD COLUMN check_out_photo_url TEXT
    """)
    op.execute("""
        ALTER TABLE attendance_records
            ADD CONSTRAINT chk_attendance_gps_out CHECK (
                (check_out_lat IS NULL) = (check_out_lng IS NULL)
            )
    """)
    op.execute("""
        ALTER TABLE attendance_records
            ADD CONSTRAINT chk_attendance_review_status CHECK (
                review_status IS NULL OR review_status IN ('pending', 'approved', 'rejected')
            )
    """)
    op.execute("""
        COMMENT ON COLUMN attendance_records.review_status IS
        'Chỉ dùng khi type=remote. NULL cho onsite/manual. pending = ngoài bán kính mọi địa điểm hợp lệ ở lần vào HOẶC ra, chờ HR duyệt qua PATCH /api/attendance/{id}/review. approved = trong bán kính cả 2 lần (hoặc HR duyệt tay). rejected = HR từ chối tay (thêm 2026-07-27, xem docs/decisions.md).'
    """)
    op.execute("""
        COMMENT ON COLUMN attendance_records.check_in_photo_url IS
        'Selfie bắt buộc lúc remote check-in. NULL cho onsite/manual.'
    """)
    op.execute("""
        COMMENT ON COLUMN attendance_records.check_out_photo_url IS
        'Selfie bắt buộc lúc remote check-out. NULL cho onsite/manual.'
    """)

    op.execute("""
        CREATE TABLE checkin_locations (
            id               UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
            name             VARCHAR(255) NOT NULL,
            address          TEXT,
            latitude         DECIMAL(10,8) NOT NULL,
            longitude        DECIMAL(11,8) NOT NULL,
            approval_status  VARCHAR(20)  NOT NULL DEFAULT 'pending',
            created_by       UUID         REFERENCES employees(id) ON DELETE SET NULL,
            created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

            CONSTRAINT chk_checkin_locations_approval_status CHECK (
                approval_status IN ('pending', 'approved', 'rejected')
            )
        )
    """)
    op.execute("""
        COMMENT ON TABLE checkin_locations IS
        'Địa điểm hợp lệ bổ sung (văn phòng khác hoặc khách hàng) cho remote check-in. Dùng chung company.gps_radius_meters, không có bán kính riêng.'
    """)
    op.execute("""
        COMMENT ON COLUMN checkin_locations.created_by IS
        'NULL nếu HR/Director tạo tay (auto approved). UUID nếu nhân viên tự đăng ký (mặc định pending).'
    """)
    op.execute("""
        COMMENT ON COLUMN checkin_locations.approval_status IS
        'pending: chờ duyệt, chưa tính vào bán kính hợp lệ | approved: HR đã duyệt, tính vào bán kính | rejected: HR từ chối.'
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS checkin_locations")
    op.execute("ALTER TABLE attendance_records DROP CONSTRAINT IF EXISTS chk_attendance_review_status")
    op.execute("ALTER TABLE attendance_records DROP CONSTRAINT IF EXISTS chk_attendance_gps_out")
    op.execute("""
        ALTER TABLE attendance_records
            DROP COLUMN IF EXISTS check_out_lat,
            DROP COLUMN IF EXISTS check_out_lng,
            DROP COLUMN IF EXISTS check_out_accuracy,
            DROP COLUMN IF EXISTS review_status,
            DROP COLUMN IF EXISTS check_in_photo_url,
            DROP COLUMN IF EXISTS check_out_photo_url
    """)
```

- [ ] **Step 4: Write `backend/app/models/checkin_location.py`**

```python
import uuid

from sqlalchemy import Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CheckinLocation(Base):
    __tablename__ = "checkin_locations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude = mapped_column(Numeric(10, 8), nullable=False)
    longitude = mapped_column(Numeric(11, 8), nullable=False)
    approval_status: Mapped[str] = mapped_column(String(20))
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
```

- [ ] **Step 5: Modify `backend/app/models/attendance_record.py`** — add the 6 new columns right after `check_in_accuracy`

```python
import uuid
from datetime import date as date_type

from sqlalchemy import Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AttendanceRecord(Base):
    __tablename__ = "attendance_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    employee_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    shift_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    date: Mapped[date_type] = mapped_column(nullable=False)
    check_in_time = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    check_out_time = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    type: Mapped[str] = mapped_column(String(20), nullable=False)
    check_in_lat = mapped_column(Numeric(10, 8), nullable=True)
    check_in_lng = mapped_column(Numeric(11, 8), nullable=True)
    check_in_accuracy = mapped_column(Numeric(8, 2), nullable=True)
    check_out_lat = mapped_column(Numeric(10, 8), nullable=True)
    check_out_lng = mapped_column(Numeric(11, 8), nullable=True)
    check_out_accuracy = mapped_column(Numeric(8, 2), nullable=True)
    review_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    check_in_photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    check_out_photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_event_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    updated_at = mapped_column(TIMESTAMP(timezone=True), nullable=False)
```

- [ ] **Step 6: Modify `backend/app/models/__init__.py`** — register `CheckinLocation`

```python
from app.models.company import Company
from app.models.office import Office
from app.models.shift import Shift
from app.models.department import Department
from app.models.employee import Employee
from app.models.refresh_token import RefreshToken
from app.models.device import Device
from app.models.device_event import DeviceEvent
from app.models.device_command import DeviceCommand
from app.models.attendance_record import AttendanceRecord
from app.models.audit_log import AuditLog
from app.models.kiosk_token import KioskToken
from app.models.visitor_log import VisitorLog
from app.models.checkin_location import CheckinLocation

__all__ = [
    "Company", "Office", "Shift", "Department", "Employee", "RefreshToken",
    "Device", "DeviceEvent", "DeviceCommand", "AttendanceRecord", "AuditLog",
    "KioskToken", "VisitorLog", "CheckinLocation",
]
```

- [ ] **Step 7: Write the failing test `backend/tests/test_remote_checkin_v2_migration.py`**

```python
import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_checkin_locations_table_exists(db_session):
    result = await db_session.execute(
        text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")
    )
    tables = {row[0] for row in result.fetchall()}
    assert "checkin_locations" in tables


@pytest.mark.asyncio
async def test_attendance_records_has_new_columns(db_session):
    result = await db_session.execute(
        text("SELECT column_name FROM information_schema.columns WHERE table_name='attendance_records'")
    )
    columns = {row[0] for row in result.fetchall()}
    for expected in (
        "check_out_lat", "check_out_lng", "check_out_accuracy",
        "review_status", "check_in_photo_url", "check_out_photo_url",
    ):
        assert expected in columns


@pytest.mark.asyncio
async def test_checkin_locations_approval_status_constraint(db_session):
    with pytest.raises(Exception):
        await db_session.execute(
            text(
                "INSERT INTO checkin_locations (name, latitude, longitude, approval_status) "
                "VALUES ('Bad', 16.0, 108.0, 'not_a_status')"
            )
        )
        await db_session.flush()
```

- [ ] **Step 8: Run migration + test to verify it fails, then passes**

Run: `cd backend && DATABASE_URL=$TEST_DATABASE_URL alembic upgrade head && pytest tests/test_remote_checkin_v2_migration.py -v`
Expected: all 3 tests PASS

- [ ] **Step 9: Log the design decision to `docs/decisions.md`**

The ERD comments added in Step 1/Step 2 reference "xem docs/decisions.md" — append this entry to the end of `docs/decisions.md` (matching the file's existing `[YYYY-MM-DD] [module] Gap: ... → Decision: ...` format) so those references resolve to something real:

```
[2026-07-27] [backend, attendance] Gap: PRD `GPS-02` (xác thực toạ độ) và M4's `remote_checkin` (thiết kế 2026-07-23) chỉ so khớp với 1 `office` cố định theo `employee.office_id`, từ chối cứng (`403 LOCATION_TOO_FAR`) nếu ngoài bán kính -- nhân viên đi công tác hợp lệ ở nơi khác không có cách nào chấm công được, HR không hề biết để xử lý tay. Review lại hệ thống chấm công Odoo cũ mà Fuwa AMS thay thế (`docs/zkteco/ATTENDANCE_SUITE_REVIEW.md`) cho thấy cách xử lý tốt hơn (ghi nhận + chờ duyệt thay vì chặn cứng) nhưng cũng phát hiện 1 lỗi bảo mật ở đó: nhân viên tự đăng ký địa điểm mới có hiệu lực ngay lập tức cho toàn công ty, không qua duyệt HR nào cả. → Decision: (1) Thay `403 LOCATION_TOO_FAR` bằng vẫn ghi nhận `attendance_record` + `review_status='pending'` khi ngoài bán kính, HR duyệt sau qua `PATCH /api/attendance/{id}/review`. (2) Thêm bảng `checkin_locations` cho phép nhiều địa điểm hợp lệ (mọi `office` đang active + địa điểm khách hàng tự đăng ký), nhưng nhân viên tự đăng ký chỉ tạo địa điểm ở trạng thái `pending` -- KHÔNG tính vào bán kính hợp lệ cho tới khi HR duyệt qua `PATCH /api/checkin-locations/{id}` -- vá đúng lỗ hổng đã thấy ở Odoo, không lặp lại. (3) Thêm chụp selfie bắt buộc (check-in + check-out) và lưu toạ độ check-out riêng (`check_out_lat/lng/accuracy`, trước đây chỉ có check-in). Chi tiết đầy đủ: `docs/superpowers/specs/2026-07-27-remote-checkin-v2-design.md`.
```

- [ ] **Step 10: Commit**

```bash
git add docs/fuwa_ams_erd.sql backend/migrations/versions/0007_remote_checkin_v2.py backend/app/models/checkin_location.py backend/app/models/attendance_record.py backend/app/models/__init__.py backend/tests/test_remote_checkin_v2_migration.py
git commit -m "feat: add checkin_locations table + attendance_records GPS/review/photo columns"
```

---

# Task 2: `checkin_locations` schema + service + API (HR CRUD + approve/reject + employee self-registration)

**Files:**
- Create: `backend/app/schemas/checkin_location.py`
- Create: `backend/app/services/checkin_location_service.py`
- Create: `backend/app/api/checkin_locations.py`
- Modify: `backend/app/main.py` — register router
- Test: `backend/tests/test_checkin_locations.py`

**Interfaces:**
- Consumes: `CheckinLocation` model (Task 1), `AppError`, `require_role`, `get_current_employee`
- Produces: `app.services.checkin_location_service.list_locations(db, approval_status=None) -> list[CheckinLocation]`
- Produces: `app.services.checkin_location_service.create_location_by_hr(db, name, address, latitude, longitude) -> CheckinLocation` — `approval_status='approved'` immediately
- Produces: `app.services.checkin_location_service.register_location_by_employee(db, employee_id, name, address, latitude, longitude) -> CheckinLocation` — `approval_status='pending'`, `created_by=employee_id`
- Produces: `app.services.checkin_location_service.set_approval_status(db, location_id, approval_status) -> CheckinLocation` — raises `AppError(404, "NOT_FOUND", ...)` if missing
- Produces: `app.services.checkin_location_service.to_location_out(location) -> dict`
- Produces: routes `GET/POST /api/checkin-locations`, `PATCH /api/checkin-locations/{id}` in `checkin_locations.py`. `POST /api/attendance/register-location` is added to the *existing* `attendance.py` router instead (Step 6 below) — `/api/attendance` already has exactly one owning router file, and this task must not fragment it into a second one at the same prefix.

- [ ] **Step 1: Write `backend/app/schemas/checkin_location.py`**

```python
from pydantic import BaseModel


class CheckinLocationCreate(BaseModel):
    name: str
    address: str | None = None
    latitude: float
    longitude: float


class CheckinLocationReview(BaseModel):
    approval_status: str


class RegisterLocationRequest(BaseModel):
    name: str
    address: str | None = None
    latitude: float
    longitude: float
```

- [ ] **Step 2: Write the failing test `backend/tests/test_checkin_locations.py`**

```python
import uuid

import pytest
from sqlalchemy import text

from app.core.security import hash_password


async def _login_as(client, db_session, email, role="HR"):
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'Test', :email, :hash, :role, true, true)"
        ),
        {"id": emp_id, "email": email, "hash": hash_password("Secret@123"), "role": role},
    )
    await db_session.commit()
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return resp.json()["data"]["access_token"], emp_id


@pytest.mark.asyncio
async def test_hr_creates_location_auto_approved(client, db_session):
    token, _ = await _login_as(client, db_session, "hr1@company.com", role="HR")

    response = await client.post(
        "/api/checkin-locations",
        json={"name": "Chi nhánh Đà Nẵng", "address": "123 Lê Duẩn", "latitude": 16.06, "longitude": 108.22},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["approval_status"] == "approved"
    assert body["name"] == "Chi nhánh Đà Nẵng"


@pytest.mark.asyncio
async def test_employee_registers_location_stays_pending(client, db_session):
    token, _ = await _login_as(client, db_session, "emp1@company.com", role="EMPLOYEE")

    response = await client.post(
        "/api/attendance/register-location",
        json={"name": "Khách hàng ABC", "latitude": 16.06, "longitude": 108.22},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["approval_status"] == "pending"


@pytest.mark.asyncio
async def test_employee_cannot_create_via_hr_route(client, db_session):
    token, _ = await _login_as(client, db_session, "emp2@company.com", role="EMPLOYEE")

    response = await client.post(
        "/api/checkin-locations",
        json={"name": "X", "latitude": 16.0, "longitude": 108.0},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_hr_approves_pending_location(client, db_session):
    token, emp_id = await _login_as(client, db_session, "hr2@company.com", role="HR")
    reg = await client.post(
        "/api/attendance/register-location",
        json={"name": "Site X", "latitude": 16.0, "longitude": 108.0},
        headers={"Authorization": f"Bearer {token}"},
    )
    location_id = reg.json()["data"]["id"]

    response = await client.patch(
        f"/api/checkin-locations/{location_id}",
        json={"approval_status": "approved"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["approval_status"] == "approved"


@pytest.mark.asyncio
async def test_list_locations_filters_by_approval_status(client, db_session):
    token, _ = await _login_as(client, db_session, "hr3@company.com", role="HR")
    await client.post(
        "/api/checkin-locations",
        json={"name": "Approved One", "latitude": 16.0, "longitude": 108.0},
        headers={"Authorization": f"Bearer {token}"},
    )

    response = await client.get(
        "/api/checkin-locations?approval_status=approved",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert all(r["approval_status"] == "approved" for r in response.json()["data"])
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd backend && pytest tests/test_checkin_locations.py -v`
Expected: FAIL — `404 Not Found` (no routes registered yet)

- [ ] **Step 4: Write `backend/app/services/checkin_location_service.py`**

```python
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.checkin_location import CheckinLocation


async def list_locations(db: AsyncSession, approval_status: str | None = None) -> list[CheckinLocation]:
    stmt = select(CheckinLocation).order_by(CheckinLocation.created_at.desc())
    if approval_status is not None:
        stmt = stmt.where(CheckinLocation.approval_status == approval_status)
    return list((await db.execute(stmt)).scalars().all())


async def create_location_by_hr(
    db: AsyncSession, name: str, address: str | None, latitude: float, longitude: float
) -> CheckinLocation:
    location = CheckinLocation(
        id=uuid.uuid4(), name=name, address=address, latitude=latitude, longitude=longitude,
        approval_status="approved", created_by=None, created_at=datetime.now(timezone.utc),
    )
    db.add(location)
    await db.commit()
    await db.refresh(location)
    return location


async def register_location_by_employee(
    db: AsyncSession, employee_id: str, name: str, address: str | None, latitude: float, longitude: float
) -> CheckinLocation:
    location = CheckinLocation(
        id=uuid.uuid4(), name=name, address=address, latitude=latitude, longitude=longitude,
        approval_status="pending", created_by=employee_id, created_at=datetime.now(timezone.utc),
    )
    db.add(location)
    await db.commit()
    await db.refresh(location)
    return location


async def set_approval_status(db: AsyncSession, location_id: str, approval_status: str) -> CheckinLocation:
    location = await db.get(CheckinLocation, location_id)
    if location is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy địa điểm")
    location.approval_status = approval_status
    await db.commit()
    await db.refresh(location)
    return location


def to_location_out(location: CheckinLocation) -> dict:
    return {
        "id": str(location.id),
        "name": location.name,
        "address": location.address,
        "latitude": float(location.latitude),
        "longitude": float(location.longitude),
        "approval_status": location.approval_status,
        "created_by": str(location.created_by) if location.created_by else None,
    }
```

- [ ] **Step 5: Write `backend/app/api/checkin_locations.py`**

```python
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.api.errors import AppError
from app.schemas.checkin_location import CheckinLocationCreate, CheckinLocationReview
from app.schemas.common import success_response
from app.services import checkin_location_service

router = APIRouter(prefix="/api/checkin-locations", tags=["checkin-locations"])


@router.get("")
async def list_locations(
    approval_status: str | None = Query(default=None),
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    rows = await checkin_location_service.list_locations(db, approval_status=approval_status)
    return success_response([checkin_location_service.to_location_out(r) for r in rows])


@router.post("")
async def create_location(
    payload: CheckinLocationCreate,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    location = await checkin_location_service.create_location_by_hr(
        db, payload.name, payload.address, payload.latitude, payload.longitude
    )
    return success_response(checkin_location_service.to_location_out(location))


@router.patch("/{location_id}")
async def review_location(
    location_id: str,
    payload: CheckinLocationReview,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    if payload.approval_status not in ("approved", "rejected"):
        raise AppError(400, "INVALID_STATUS", "approval_status phải là approved hoặc rejected")
    location = await checkin_location_service.set_approval_status(db, location_id, payload.approval_status)
    return success_response(checkin_location_service.to_location_out(location))
```

Note: `POST /api/attendance/register-location` is **not** defined here — `/api/attendance` already has one owning router (`app/api/attendance.py`), so the employee-facing registration route is added there instead (Step 6).

- [ ] **Step 6: Add `POST /api/attendance/register-location` to the existing `backend/app/api/attendance.py`**

Add to the imports:
```python
from app.schemas.checkin_location import RegisterLocationRequest
from app.services import checkin_location_service
```

Add the route (anywhere after `router = APIRouter(...)`, e.g. right after `post_remote_checkin`):
```python
@router.post("/register-location")
async def register_location(
    payload: RegisterLocationRequest,
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    location = await checkin_location_service.register_location_by_employee(
        db, current["id"], payload.name, payload.address, payload.latitude, payload.longitude
    )
    return success_response(checkin_location_service.to_location_out(location))
```

- [ ] **Step 7: Modify `backend/app/main.py`** — register the new router

```python
from app.api.checkin_locations import router as checkin_locations_router
```

Add near the other `include_router` calls (after `offices_router`):

```python
app.include_router(checkin_locations_router)
```

- [ ] **Step 8: Run test to verify it passes**

Run: `cd backend && pytest tests/test_checkin_locations.py -v`
Expected: 5 passed

- [ ] **Step 9: Commit**

```bash
git add backend/app/schemas/checkin_location.py backend/app/services/checkin_location_service.py backend/app/api/checkin_locations.py backend/app/api/attendance.py backend/app/main.py backend/tests/test_checkin_locations.py
git commit -m "feat: add checkin_locations CRUD + approval + employee self-registration"
```

---

# Task 3: Rewrite `remote_checkin` — multi-location matching, review_status, check-out GPS, mandatory selfie

**Files:**
- Modify: `backend/app/services/attendance_service.py`
- Modify: `backend/app/api/attendance.py`
- Modify: `backend/app/schemas/attendance.py` — remove now-unused `RemoteCheckinRequest`
- Modify: `backend/tests/test_attendance.py` — replace remote-checkin test block

**Interfaces:**
- Consumes: `CheckinLocation` model (Task 1), `upload_service.validate_and_save_image` (existing, M4-file-upload)
- Produces: `app.services.attendance_service.find_nearest_location(db, latitude, longitude) -> tuple[float, dict | None]` — `dict` is `{"name": str, "type": "office"|"checkin_location"}` or `None` if no candidate exists at all
- Produces: `app.services.attendance_service.remote_checkin(db, employee_id, latitude, longitude, accuracy, photo, now=None) -> dict` — **signature changed**: `photo` (an `UploadFile`) is now a required positional param before `now`. Errors: `403 REMOTE_NOT_ALLOWED`, `409 ALREADY_CHECKED_OUT`, `400 INVALID_FILE`. `LOCATION_TOO_FAR`, `OFFICE_NOT_ASSIGNED`, `OFFICE_NO_COORDINATES` are **removed**.

- [ ] **Step 1: Replace the remote-checkin test block in `backend/tests/test_attendance.py`**

Find and delete these 5 tests (they test behavior being removed): `test_remote_checkin_creates_record_within_radius`, `test_remote_checkin_second_call_checks_out`, `test_remote_checkin_third_call_returns_409`, `test_remote_checkin_rejects_when_allow_remote_false`, `test_remote_checkin_rejects_location_too_far`, `test_remote_checkin_rejects_when_no_office_assigned`, `test_remote_checkin_rejects_when_office_has_no_coordinates`, `test_remote_checkin_overnight_checkout_updates_previous_day_record`, and the standalone `test_remote_checkin_request_requires_latitude_and_longitude` (tests a schema being deleted in Step 5). Also delete the now-unused `from app.schemas.attendance import RemoteCheckinRequest` import and the `from pydantic import ValidationError` import if nothing else in the file uses them.

Replace with (append at the same location):

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_attendance.py -k remote_checkin -v`
Expected: FAIL — old signature/behavior still in place (e.g. `TypeError: remote_checkin() missing 1 required positional argument: 'photo'` or 404/403 mismatches)

- [ ] **Step 3: Remove `RemoteCheckinRequest` from `backend/app/schemas/attendance.py`**

Delete the class:
```python
class RemoteCheckinRequest(BaseModel):
    latitude: float
    longitude: float
    accuracy: float | None = None
```
(leave `AttendanceEditRequest` and `AttendanceManualCreate` untouched)

- [ ] **Step 4: Rewrite the remote check-in section of `backend/app/services/attendance_service.py`**

Add these imports at the top (alongside existing ones):
```python
from fastapi import Request, UploadFile

from app.models.checkin_location import CheckinLocation
from app.services import upload_service
```

Replace the existing `remote_checkin` function (and add `find_nearest_location` right before it) with:

```python
async def find_nearest_location(db: AsyncSession, latitude: float, longitude: float) -> tuple[float, dict | None]:
    candidates: list[tuple[str, str, float, float]] = []

    offices = (await db.execute(select(Office).where(Office.is_active == True))).scalars().all()  # noqa: E712
    for o in offices:
        if o.latitude is not None and o.longitude is not None:
            candidates.append((o.name, "office", float(o.latitude), float(o.longitude)))

    locations = (
        await db.execute(select(CheckinLocation).where(CheckinLocation.approval_status == "approved"))
    ).scalars().all()
    for loc in locations:
        candidates.append((loc.name, "checkin_location", float(loc.latitude), float(loc.longitude)))

    if not candidates:
        return float("inf"), None

    name, loc_type, lat, lng = min(
        candidates, key=lambda c: haversine_distance_meters(latitude, longitude, c[2], c[3])
    )
    distance = haversine_distance_meters(latitude, longitude, lat, lng)
    return distance, {"name": name, "type": loc_type}


async def remote_checkin(
    db: AsyncSession,
    employee_id: str,
    latitude: float,
    longitude: float,
    accuracy: float | None,
    photo: UploadFile,
    now: datetime | None = None,
) -> dict:
    now = now or datetime.now(timezone.utc)

    employee = await db.get(Employee, employee_id)
    if not employee.allow_remote:
        raise AppError(403, "REMOTE_NOT_ALLOWED", "Tài khoản này không được phép chấm công remote")

    photo_url = await upload_service.validate_and_save_image(photo, f"attendance-selfies/{uuid.uuid4()}.jpg", "JPEG")

    company = (await db.execute(select(Company).limit(1))).scalar_one()
    radius = company.gps_radius_meters
    distance, matched_location = await find_nearest_location(db, latitude, longitude)
    in_range = distance <= radius

    shift = await db.get(Shift, employee.shift_id)
    today = now.astimezone(VN_TZ).date()

    record = await _find_attendance_record(db, employee.id, shift.id, today)
    if record is None and shift.is_overnight:
        prev_day = today - timedelta(days=1)
        prev_record = await _find_attendance_record(db, employee.id, shift.id, prev_day)
        if prev_record is not None:
            record = prev_record
            today = prev_day

    is_new = record is None
    if is_new:
        record = AttendanceRecord(
            id=uuid.uuid4(), employee_id=employee.id, shift_id=shift.id, date=today,
            check_in_time=now, type="remote", status=calculate_status(now, None, today, shift),
            check_in_lat=latitude, check_in_lng=longitude, check_in_accuracy=accuracy,
            check_in_photo_url=photo_url,
            review_status="approved" if in_range else "pending",
            created_at=now, updated_at=now,
        )
        db.add(record)
        action = "check_in"
    elif record.check_out_time is None:
        record.check_out_time = now
        record.status = calculate_status(record.check_in_time, record.check_out_time, record.date, shift)
        # Cross-type closure is pre-existing behavior (an onsite/manual record can already be
        # closed out through a different channel than it was opened) -- the new GPS/photo/review
        # fields are remote-only per the ERD's documented invariant ("NULL cho onsite/manual"),
        # so they're only written when the record being closed was itself opened as type=remote.
        if record.type == "remote":
            record.check_out_lat = latitude
            record.check_out_lng = longitude
            record.check_out_accuracy = accuracy
            record.check_out_photo_url = photo_url
            # A HR rejection is a deliberate human decision -- checkout re-evaluation only ever
            # toggles between approved/pending, never overrides an existing 'rejected'.
            if record.review_status != "rejected":
                record.review_status = "approved" if (record.review_status == "approved" and in_range) else "pending"
        record.updated_at = now
        action = "check_out"
    else:
        raise AppError(409, "ALREADY_CHECKED_OUT", "Đã check-out trong ca hôm nay")

    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        if not is_new:
            raise
        existing = await _find_attendance_record(db, employee.id, shift.id, today)
        existing.check_out_time = now
        existing.status = calculate_status(existing.check_in_time, existing.check_out_time, existing.date, shift)
        if existing.type == "remote":
            existing.check_out_lat = latitude
            existing.check_out_lng = longitude
            existing.check_out_accuracy = accuracy
            existing.check_out_photo_url = photo_url
            if existing.review_status != "rejected":
                existing.review_status = "approved" if (existing.review_status == "approved" and in_range) else "pending"
        existing.updated_at = now
        record = existing
        action = "check_out"

    await db.commit()
    await db.refresh(record)
    return {
        "id": str(record.id),
        "status": record.status,
        "action": action,
        "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
        "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
        "distance_meters": round(distance) if distance != float("inf") else None,
        "matched_location": matched_location if in_range else None,
        "review_status": record.review_status,
    }
```

`resolve_gps_radius` is left in place for now — it is still called by `get_attendance_detail`'s office lookup until Task 4 removes that block too. Do not delete it in this task; Task 4 removes it once its last caller is gone.

- [ ] **Step 5: Modify `backend/app/api/attendance.py`** — multipart route

Replace imports:
```python
from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
```
(drop `RemoteCheckinRequest` from the `from app.schemas.attendance import ...` line)

Replace the route:
```python
@router.post("/remote-checkin")
async def post_remote_checkin(
    latitude: float = Form(...),
    longitude: float = Form(...),
    accuracy: float | None = Form(default=None),
    photo: UploadFile = File(...),
    current: dict = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
):
    result = await attendance_service.remote_checkin(
        db, current["id"], latitude, longitude, accuracy, photo
    )
    return success_response(result)
```

- [ ] **Step 6: Run test to verify it passes**

Run: `cd backend && pytest tests/test_attendance.py tests/test_checkin_locations.py -v`
Expected: all pass

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/attendance_service.py backend/app/api/attendance.py backend/app/schemas/attendance.py backend/tests/test_attendance.py
git commit -m "feat: remote check-in matches any office + approved locations, records out-of-range as pending, requires selfie"
```

---

# Task 4: HR review endpoint + extend attendance detail with review/photo/location fields

**Files:**
- Modify: `backend/app/services/attendance_service.py` — add `set_review_status`, extend `get_attendance_detail`
- Modify: `backend/app/schemas/attendance.py` — add `AttendanceReviewRequest`
- Modify: `backend/app/api/attendance.py` — add `PATCH /{record_id}/review`
- Modify: `backend/tests/test_attendance.py`

**Interfaces:**
- Consumes: `write_audit_log` (existing), `require_role` (existing)
- Produces: `app.services.attendance_service.set_review_status(db, record_id, review_status, changed_by, request) -> AttendanceRecord` — raises `AppError(404, "NOT_FOUND", ...)`, `AppError(400, "INVALID_STATUS", ...)` if not `approved`/`rejected`
- Produces: `get_attendance_detail` response gains `review_status`, `check_in_photo_url`, `check_out_photo_url`, and `location.check_out_lat/lng`

- [ ] **Step 1: Write the failing tests — append to `backend/tests/test_attendance.py`**

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_attendance.py -k review -v`
Expected: FAIL — `404 Not Found` (no route yet)

- [ ] **Step 3: Add `AttendanceReviewRequest` to `backend/app/schemas/attendance.py`**

```python
class AttendanceReviewRequest(BaseModel):
    review_status: str
```

- [ ] **Step 4: Add `set_review_status` to `backend/app/services/attendance_service.py`** (append near `update_attendance_record`)

```python
async def set_review_status(
    db: AsyncSession, record_id: str, review_status: str, changed_by: str, request: Request
) -> AttendanceRecord:
    if review_status not in ("approved", "rejected"):
        raise AppError(400, "INVALID_STATUS", "review_status phải là approved hoặc rejected")

    record = await db.get(AttendanceRecord, record_id)
    if record is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy bản ghi chấm công")

    old_values = {"review_status": record.review_status}
    record.review_status = review_status
    record.updated_at = datetime.now(timezone.utc)
    new_values = {"review_status": record.review_status}

    await write_audit_log(db, "attendance_records", str(record.id), "UPDATE", old_values, new_values, changed_by, request)
    await db.commit()
    await db.refresh(record)
    return record
```

- [ ] **Step 5: Extend `get_attendance_detail`** — modify the return dict and `location` block

Replace the `location` block:
```python
    location = None
    if record.check_in_lat is not None:
        distance, matched_location = await find_nearest_location(db, float(record.check_in_lat), float(record.check_in_lng))
        location = {
            "check_in_lat": float(record.check_in_lat),
            "check_in_lng": float(record.check_in_lng),
            "check_out_lat": float(record.check_out_lat) if record.check_out_lat is not None else None,
            "check_out_lng": float(record.check_out_lng) if record.check_out_lng is not None else None,
            "matched_location": matched_location,
        }
```

Replace the final return dict's tail (after `"type": record.type,`):
```python
        "type": record.type,
        "review_status": record.review_status,
        "check_in_photo_url": record.check_in_photo_url,
        "check_out_photo_url": record.check_out_photo_url,
        "device": device,
```

Remove the old `office_info` computation entirely — the block that reads:
```python
        office_info = None
        if employee.office_id is not None:
            office = await db.get(Office, employee.office_id)
            if office is not None and office.latitude is not None and office.longitude is not None:
                company = (await db.execute(select(Company).limit(1))).scalar_one()
                office_info = {
                    "name": office.name,
                    "latitude": float(office.latitude),
                    "longitude": float(office.longitude),
                    "radius_meters": resolve_gps_radius(office, company),
                }
```
is deleted outright (it belonged to the old single-office model; `matched_location` in the new `location` dict above replaces it).

- [ ] **Step 6: Remove now-dead `resolve_gps_radius`**

`resolve_gps_radius` has no remaining callers after Step 5 (its only two call sites were the old `remote_checkin`, already replaced in Task 3, and the `office_info` block just deleted). Delete the function itself from `backend/app/services/attendance_service.py`:
```python
def resolve_gps_radius(office, company) -> int:
    return office.gps_radius_meters if office.gps_radius_meters is not None else company.gps_radius_meters
```
and delete its two dedicated tests from `backend/tests/test_attendance.py`: `test_resolve_gps_radius_uses_office_radius_when_set`, `test_resolve_gps_radius_falls_back_to_company_when_office_radius_is_null`.

- [ ] **Step 7: Add the route to `backend/app/api/attendance.py`**

```python
@router.patch("/{record_id}/review")
async def review_record(
    record_id: str,
    payload: AttendanceReviewRequest,
    request: Request,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    record = await attendance_service.set_review_status(db, record_id, payload.review_status, current["id"], request)
    return success_response({"id": str(record.id), "review_status": record.review_status})
```

Add `AttendanceReviewRequest` to the existing schema import line.

- [ ] **Step 8: Run test to verify it passes**

Run: `cd backend && pytest tests/test_attendance.py -v`
Expected: all pass

- [ ] **Step 9: Commit**

```bash
git add backend/app/services/attendance_service.py backend/app/schemas/attendance.py backend/app/api/attendance.py backend/tests/test_attendance.py
git commit -m "feat: add HR review endpoint for pending remote check-ins, extend attendance detail"
```

---

# Task 5: Dashboard `pending_review_count`

**Files:**
- Modify: `backend/app/services/dashboard_service.py`
- Modify: `backend/tests/test_dashboard.py`

**Interfaces:**
- Produces: `_compute_dashboard_summary` result gains `stats.pending_review_count`

- [ ] **Step 1: Write the failing test — append to `backend/tests/test_dashboard.py`**

Find the existing test file's insert helpers (`_insert_employee`/similar) and add:

```python
@pytest.mark.asyncio
async def test_dashboard_counts_pending_review_records(db_session):
    from datetime import datetime, timezone
    import uuid as uuid_module
    from app.services.dashboard_service import _compute_dashboard_summary

    shift_id = str(uuid_module.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time, working_days) "
            "VALUES (:id, 'Ca test', '08:00', '17:00', '{1,2,3,4,5,6,7}')"
        ),
        {"id": shift_id},
    )
    emp_id = str(uuid_module.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, shift_id, allow_remote, is_active) "
            "VALUES (:id, 'Pending Emp', :email, 'x', 'EMPLOYEE', :shift_id, true, true)"
        ),
        {"id": emp_id, "email": f"{uuid_module.uuid4().hex[:8]}@company.com", "shift_id": shift_id},
    )
    now = datetime.now(timezone.utc)
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (id, employee_id, shift_id, date, check_in_time, status, type, review_status) "
            "VALUES (:id, :emp_id, :shift_id, :date, :now, 'on_time', 'remote', 'pending')"
        ),
        {"id": str(uuid_module.uuid4()), "emp_id": emp_id, "shift_id": shift_id, "date": now.date(), "now": now},
    )
    await db_session.commit()

    summary = await _compute_dashboard_summary(db_session, now=now)

    assert summary["stats"]["pending_review_count"] == 1
```

`backend/tests/test_dashboard.py` already has `from sqlalchemy import text` at the top of the file, so no new import is needed.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_dashboard.py -k pending_review -v`
Expected: FAIL — `KeyError: 'pending_review_count'`

- [ ] **Step 3: Modify `backend/app/services/dashboard_service.py`**

Add right after the `remote = sum(...)` line:
```python
    pending_review_count = sum(1 for r in records if r.review_status == "pending")
```

Add `"pending_review_count": pending_review_count,` to the `"stats"` dict (after `"late_no_checkin": late_no_checkin,`).

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && pytest tests/test_dashboard.py -v`
Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/dashboard_service.py backend/tests/test_dashboard.py
git commit -m "feat: add pending_review_count to dashboard summary"
```

---

# Task 6: Frontend API layer — `checkinLocations.js` + `attendance.js` multipart

**Files:**
- Create: `frontend/src/api/checkinLocations.js`
- Modify: `frontend/src/api/attendance.js`

**Interfaces:**
- Produces: `getCheckinLocations(approvalStatus?)`, `createCheckinLocation(payload)`, `reviewCheckinLocation(id, approvalStatus)`
- Produces: `postRemoteCheckin({ latitude, longitude, accuracy, photo })` — **signature changed**, now takes a `photo` (Blob/File) and sends `multipart/form-data`
- Produces: `postRegisterLocation(payload)`, `patchAttendanceReview(id, reviewStatus)`

- [ ] **Step 1: Write `frontend/src/api/checkinLocations.js`**

```javascript
import { api } from './client';

export async function getCheckinLocations(approvalStatus) {
  const { data } = await api.get('/api/checkin-locations', { params: approvalStatus ? { approval_status: approvalStatus } : {} });
  return data.data;
}

export async function createCheckinLocation(payload) {
  const { data } = await api.post('/api/checkin-locations', payload);
  return data.data;
}

export async function reviewCheckinLocation(id, approvalStatus) {
  const { data } = await api.patch(`/api/checkin-locations/${id}`, { approval_status: approvalStatus });
  return data.data;
}
```

- [ ] **Step 2: Modify `frontend/src/api/attendance.js`** — replace `postRemoteCheckin`, add 2 new functions

```javascript
export async function postRemoteCheckin({ latitude, longitude, accuracy, photo }) {
  const formData = new FormData();
  formData.append('latitude', latitude);
  formData.append('longitude', longitude);
  if (accuracy != null) formData.append('accuracy', accuracy);
  formData.append('photo', photo);
  const { data } = await api.post('/api/attendance/remote-checkin', formData);
  return data.data;
}

export async function postRegisterLocation(payload) {
  const { data } = await api.post('/api/attendance/register-location', payload);
  return data.data;
}

export async function patchAttendanceReview(id, reviewStatus) {
  const { data } = await api.patch(`/api/attendance/${id}/review`, { review_status: reviewStatus });
  return data.data;
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/api/checkinLocations.js frontend/src/api/attendance.js
git commit -m "feat: add checkin-locations API client + switch remote check-in to multipart"
```

(No standalone test file for this task — both functions are exercised end-to-end by the component tests in Tasks 7 and 8. Skipping a redundant unit test here matches the existing pattern: `api/offices.js` and `api/attendance.js`'s other functions have no dedicated test file either.)

---

# Task 7: `CheckinLocationsPanel.jsx` — HR location management tab

**Files:**
- Create: `frontend/src/hooks/useCheckinLocations.js`
- Create: `frontend/src/pages/organization/CheckinLocationsPanel.jsx`
- Test: `frontend/src/pages/organization/CheckinLocationsPanel.test.jsx`
- Modify: `frontend/src/pages/Organization.jsx` — add tab

**Interfaces:**
- Consumes: `getCheckinLocations`, `createCheckinLocation`, `reviewCheckinLocation` (Task 6)
- Produces: `useCheckinLocations()` — `{ locations, error, refetch }`, mirrors `useOffices()`

- [ ] **Step 1: Write `frontend/src/hooks/useCheckinLocations.js`**

```javascript
import { useEffect, useState, useCallback } from 'react';
import { getCheckinLocations } from '../api/checkinLocations';

export function useCheckinLocations() {
  const [locations, setLocations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refetch = useCallback(() => {
    setLoading(true);
    setError(null);
    getCheckinLocations()
      .then(setLocations)
      .catch((err) => setError(err.response?.data?.error?.message || 'Không tải được địa điểm'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    refetch();
  }, [refetch]);

  return { locations, loading, error, refetch };
}
```

- [ ] **Step 2: Write the failing test `frontend/src/pages/organization/CheckinLocationsPanel.test.jsx`**

```javascript
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import CheckinLocationsPanel from './CheckinLocationsPanel';

vi.mock('../../api/checkinLocations', () => ({
  getCheckinLocations: vi.fn(),
  createCheckinLocation: vi.fn(),
  reviewCheckinLocation: vi.fn(),
}));

import { getCheckinLocations, createCheckinLocation, reviewCheckinLocation } from '../../api/checkinLocations';

describe('CheckinLocationsPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    getCheckinLocations.mockResolvedValue([
      { id: 'l1', name: 'Khách hàng ABC', address: '', latitude: 16.0, longitude: 108.0, approval_status: 'pending', created_by: 'e1' },
      { id: 'l2', name: 'Chi nhánh HN', address: '', latitude: 21.0, longitude: 105.0, approval_status: 'approved', created_by: null },
    ]);
  });

  it('renders locations with approval status badges', async () => {
    render(<CheckinLocationsPanel />);
    expect(await screen.findByText('Khách hàng ABC')).toBeInTheDocument();
    expect(screen.getByText('Chờ duyệt')).toBeInTheDocument();
    expect(screen.getByText('Đã duyệt')).toBeInTheDocument();
  });

  it('approves a pending location', async () => {
    reviewCheckinLocation.mockResolvedValue({});
    render(<CheckinLocationsPanel />);
    await screen.findByText('Khách hàng ABC');

    fireEvent.click(screen.getByRole('button', { name: 'Duyệt' }));

    await waitFor(() => expect(reviewCheckinLocation).toHaveBeenCalledWith('l1', 'approved'));
  });

  it('creates a new location via the form', async () => {
    createCheckinLocation.mockResolvedValue({});
    render(<CheckinLocationsPanel />);
    await screen.findByText('Khách hàng ABC');

    fireEvent.change(screen.getByLabelText('Tên địa điểm'), { target: { value: 'Kho HCM' } });
    fireEvent.change(screen.getByLabelText('Vĩ độ (lat)'), { target: { value: '10.5' } });
    fireEvent.change(screen.getByLabelText('Kinh độ (lng)'), { target: { value: '106.5' } });
    fireEvent.click(screen.getByRole('button', { name: 'Thêm địa điểm' }));

    await waitFor(() =>
      expect(createCheckinLocation).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'Kho HCM', latitude: 10.5, longitude: 106.5 })
      )
    );
  });
});
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/pages/organization/CheckinLocationsPanel.test.jsx`
Expected: FAIL — module not found

- [ ] **Step 4: Write `frontend/src/pages/organization/CheckinLocationsPanel.jsx`**

```javascript
import { useState } from 'react';
import Input from '../../components/forms/Input';
import Button from '../../components/forms/Button';
import Badge from '../../components/feedback/Badge';
import Table from '../../components/data-display/Table';
import { useCheckinLocations } from '../../hooks/useCheckinLocations';
import { createCheckinLocation, reviewCheckinLocation } from '../../api/checkinLocations';

const EMPTY_LOCATION = { name: '', address: '', latitude: '', longitude: '' };

const APPROVAL_BADGE = {
  pending: { tone: 'warning', label: 'Chờ duyệt' },
  approved: { tone: 'success', label: 'Đã duyệt' },
  rejected: { tone: 'danger', label: 'Từ chối' },
};

function CheckinLocationsPanel() {
  const { locations, error, refetch } = useCheckinLocations();
  const [form, setForm] = useState(EMPTY_LOCATION);
  const [saveError, setSaveError] = useState('');
  const [actionError, setActionError] = useState('');

  async function submit() {
    setSaveError('');
    try {
      await createCheckinLocation({
        name: form.name,
        address: form.address || null,
        latitude: Number(form.latitude),
        longitude: Number(form.longitude),
      });
      setForm(EMPTY_LOCATION);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được địa điểm');
    }
  }

  async function review(id, approvalStatus) {
    setActionError('');
    try {
      await reviewCheckinLocation(id, approvalStatus);
      refetch();
    } catch (err) {
      setActionError(err.response?.data?.error?.message || 'Không cập nhật được trạng thái');
    }
  }

  return (
    <div>
      <div className="bg-white border border-line rounded-xl p-5 mb-4">
        <div className="text-[15.5px] font-bold mb-4">Thêm địa điểm</div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-3.5">
          <Input label="Tên địa điểm" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Địa chỉ" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
          <Input label="Vĩ độ (lat)" value={form.latitude} onChange={(e) => setForm({ ...form, latitude: e.target.value })} />
          <Input label="Kinh độ (lng)" value={form.longitude} onChange={(e) => setForm({ ...form, longitude: e.target.value })} />
        </div>
        <div className="flex justify-end">
          <Button variant="primary" onClick={submit}>Thêm địa điểm</Button>
        </div>
        {saveError && <div className="text-[13px] text-danger mt-2">{saveError}</div>}
      </div>
      {error && <div className="text-sm text-danger mb-2">{error}</div>}
      {actionError && <div className="text-sm text-danger mb-2">{actionError}</div>}
      <Table
        rowKey="id"
        columns={[
          { key: 'name', label: 'Tên', render: (l) => <span className="font-semibold">{l.name}</span> },
          { key: 'address', label: 'Địa chỉ' },
          {
            key: 'status',
            label: 'Trạng thái',
            render: (l) => <Badge tone={APPROVAL_BADGE[l.approval_status].tone}>{APPROVAL_BADGE[l.approval_status].label}</Badge>,
          },
          { key: 'created_by', label: 'Người đăng ký', render: (l) => (l.created_by ? 'Nhân viên' : '—') },
          {
            key: 'actions',
            label: 'Thao tác',
            render: (l) =>
              l.approval_status === 'pending' ? (
                <div className="flex gap-2">
                  <button type="button" onClick={() => review(l.id, 'approved')} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">
                    Duyệt
                  </button>
                  <button type="button" onClick={() => review(l.id, 'rejected')} className="px-3 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">
                    Từ chối
                  </button>
                </div>
              ) : null,
          },
        ]}
        rows={locations}
      />
    </div>
  );
}

export default CheckinLocationsPanel;
```

`frontend/src/components/forms/Input.jsx` already wires `label` to the input via `useId()` + `htmlFor`/`id`, so `getByLabelText` in the test above works with no changes to that component.

- [ ] **Step 5: Run test to verify it passes**

Run: `cd frontend && npx vitest run src/pages/organization/CheckinLocationsPanel.test.jsx`
Expected: 3 passed

- [ ] **Step 6: Modify `frontend/src/pages/Organization.jsx`** — add the tab

```javascript
import { useState } from 'react';
import PillTabs from '../components/navigation/PillTabs';
import ShiftsPanel from './organization/ShiftsPanel';
import DepartmentsPanel from './organization/DepartmentsPanel';
import OfficesPanel from './organization/OfficesPanel';
import CheckinLocationsPanel from './organization/CheckinLocationsPanel';

function Organization() {
  const [sub, setSub] = useState('shifts');
  return (
    <div>
      <div className="text-[22px] font-extrabold font-display mb-5">Ca làm, Phòng ban & Cơ sở</div>
      <div className="mb-5">
        <PillTabs
          tabs={[
            { id: 'shifts', label: 'Ca làm' },
            { id: 'departments', label: 'Phòng ban' },
            { id: 'offices', label: 'Cơ sở' },
            { id: 'checkin-locations', label: 'Địa điểm chấm công' },
          ]}
          activeId={sub}
          onSelect={setSub}
        />
      </div>
      {sub === 'shifts' && <ShiftsPanel />}
      {sub === 'departments' && <DepartmentsPanel />}
      {sub === 'offices' && <OfficesPanel />}
      {sub === 'checkin-locations' && <CheckinLocationsPanel />}
    </div>
  );
}

export default Organization;
```

- [ ] **Step 7: Commit**

```bash
git add frontend/src/hooks/useCheckinLocations.js frontend/src/pages/organization/CheckinLocationsPanel.jsx frontend/src/pages/organization/CheckinLocationsPanel.test.jsx frontend/src/pages/Organization.jsx
git commit -m "feat: add Địa điểm chấm công tab for HR to manage/approve checkin locations"
```

---

# Task 8: `RemoteCheckin.jsx` — camera capture + out-of-range register-location flow

**Files:**
- Modify: `frontend/src/pages/RemoteCheckin.jsx`
- Modify: `frontend/src/pages/RemoteCheckin.test.jsx`

**Interfaces:**
- Consumes: `postRemoteCheckin` (Task 6, new signature), `postRegisterLocation` (Task 6)

- [ ] **Step 1: Replace `frontend/src/pages/RemoteCheckin.test.jsx`**

```javascript
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import RemoteCheckin from './RemoteCheckin';

vi.mock('../api/attendance', () => ({
  postRemoteCheckin: vi.fn(),
  postRegisterLocation: vi.fn(),
}));

import { postRemoteCheckin, postRegisterLocation } from '../api/attendance';

function mockCamera() {
  const track = { stop: vi.fn() };
  global.navigator.mediaDevices = {
    getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [track] }),
  };
}

describe('RemoteCheckin', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    global.navigator.geolocation = { getCurrentPosition: vi.fn() };
    mockCamera();
    // jsdom has no real <video>/<canvas> pixel pipeline -- stub the capture output.
    HTMLCanvasElement.prototype.toBlob = vi.fn((cb) => cb(new Blob(['fake'], { type: 'image/jpeg' })));
  });

  function checkinAndOpenCamera() {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((success) => {
      success({ coords: { latitude: 16.0678, longitude: 108.2208, accuracy: 10 } });
    });
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));
  }

  it('captures a photo then submits with the position and photo', async () => {
    postRemoteCheckin.mockResolvedValue({
      id: 'r1', action: 'check_in', check_in_time: '2026-07-27T01:20:00+00:00', check_out_time: null,
      distance_meters: 12, matched_location: { name: 'Trụ sở chính', type: 'office' }, review_status: 'approved',
    });

    render(<RemoteCheckin />);
    checkinAndOpenCamera();

    await screen.findByRole('button', { name: 'Chụp ảnh' });
    fireEvent.click(screen.getByRole('button', { name: 'Chụp ảnh' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Gửi' }));

    expect(await screen.findByText(/Đã check-in/)).toBeInTheDocument();
    expect(postRemoteCheckin).toHaveBeenCalledWith(
      expect.objectContaining({ latitude: 16.0678, longitude: 108.2208, accuracy: 10, photo: expect.any(Blob) })
    );
  });

  it('shows a pending-review banner with a register-location button when out of range', async () => {
    postRemoteCheckin.mockResolvedValue({
      id: 'r1', action: 'check_in', check_in_time: '2026-07-27T01:20:00+00:00', check_out_time: null,
      distance_meters: 2395, matched_location: null, review_status: 'pending',
    });

    render(<RemoteCheckin />);
    checkinAndOpenCamera();
    await screen.findByRole('button', { name: 'Chụp ảnh' });
    fireEvent.click(screen.getByRole('button', { name: 'Chụp ảnh' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Gửi' }));

    expect(await screen.findByText(/HR sẽ xem xét/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Đăng ký địa điểm này' })).toBeInTheDocument();
  });

  it('registers a new location from the pending-review screen', async () => {
    postRemoteCheckin.mockResolvedValue({
      id: 'r1', action: 'check_in', check_in_time: '2026-07-27T01:20:00+00:00', check_out_time: null,
      distance_meters: 2395, matched_location: null, review_status: 'pending',
    });
    postRegisterLocation.mockResolvedValue({ id: 'l1', approval_status: 'pending' });

    render(<RemoteCheckin />);
    checkinAndOpenCamera();
    await screen.findByRole('button', { name: 'Chụp ảnh' });
    fireEvent.click(screen.getByRole('button', { name: 'Chụp ảnh' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Gửi' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Đăng ký địa điểm này' }));

    fireEvent.change(screen.getByLabelText('Tên địa điểm'), { target: { value: 'Khách hàng XYZ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Gửi đăng ký' }));

    await waitFor(() =>
      expect(postRegisterLocation).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'Khách hàng XYZ', latitude: 16.0678, longitude: 108.2208 })
      )
    );
    expect(await screen.findByText(/Đã gửi, chờ HR duyệt/)).toBeInTheDocument();
  });

  it('shows an error message when geolocation permission is denied', async () => {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((_success, error) => {
      error({ code: 1, message: 'User denied Geolocation' });
    });

    render(<RemoteCheckin />);
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));

    expect(await screen.findByText(/Không lấy được vị trí/)).toBeInTheDocument();
  });

  it('shows an error message when camera permission is denied', async () => {
    global.navigator.geolocation.getCurrentPosition.mockImplementation((success) => {
      success({ coords: { latitude: 16.0678, longitude: 108.2208, accuracy: 10 } });
    });
    global.navigator.mediaDevices.getUserMedia = vi.fn().mockRejectedValue(new Error('denied'));

    render(<RemoteCheckin />);
    fireEvent.click(screen.getByRole('button', { name: 'Chấm công' }));

    expect(await screen.findByText(/Không truy cập được camera/)).toBeInTheDocument();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/pages/RemoteCheckin.test.jsx`
Expected: FAIL — current component has no camera step, old `postRemoteCheckin` call shape

- [ ] **Step 3: Rewrite `frontend/src/pages/RemoteCheckin.jsx`**

```javascript
import { useEffect, useRef, useState } from 'react';
import Button from '../components/forms/Button';
import Input from '../components/forms/Input';
import { postRemoteCheckin, postRegisterLocation } from '../api/attendance';
import { formatTime } from '../lib/time';

function RemoteCheckin() {
  const [status, setStatus] = useState('idle'); // idle | camera | loading | done | error
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [position, setPosition] = useState(null);
  const [photoBlob, setPhotoBlob] = useState(null);
  const [registerForm, setRegisterForm] = useState(null); // null | { name: '' }
  const [registerDone, setRegisterDone] = useState(false);

  const videoRef = useRef(null);
  const streamRef = useRef(null);

  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  function handleCheckin() {
    setStatus('loading');
    setError('');
    if (!navigator.geolocation) {
      setStatus('error');
      setError('Trình duyệt không hỗ trợ định vị GPS');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        setPosition({ latitude: pos.coords.latitude, longitude: pos.coords.longitude, accuracy: pos.coords.accuracy });
        try {
          const stream = await navigator.mediaDevices.getUserMedia({ video: true });
          streamRef.current = stream;
          setStatus('camera');
          if (videoRef.current) videoRef.current.srcObject = stream;
        } catch {
          setStatus('error');
          setError('Không truy cập được camera — vui lòng cho phép quyền camera trong trình duyệt');
        }
      },
      () => {
        setStatus('error');
        setError('Không lấy được vị trí — vui lòng cho phép quyền định vị trong trình duyệt');
      }
    );
  }

  function capturePhoto() {
    const video = videoRef.current;
    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth || 320;
    canvas.height = video.videoHeight || 240;
    const ctx = canvas.getContext('2d');
    if (!ctx) {
      setStatus('error');
      setError('Không chụp được ảnh, vui lòng thử lại');
      return;
    }
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => setPhotoBlob(blob), 'image/jpeg');
  }

  function stopCamera() {
    streamRef.current?.getTracks().forEach((t) => t.stop());
  }

  async function submitCheckin() {
    setStatus('loading');
    try {
      const data = await postRemoteCheckin({ ...position, photo: photoBlob });
      setResult(data);
      setStatus('done');
      stopCamera();
    } catch (err) {
      stopCamera();
      setStatus('error');
      setError(err.response?.data?.error?.message || 'Không chấm công được, vui lòng thử lại');
    }
  }

  async function submitRegisterLocation() {
    try {
      await postRegisterLocation({
        name: registerForm.name,
        latitude: position.latitude,
        longitude: position.longitude,
      });
      setRegisterDone(true);
    } catch {
      // best-effort UI only -- registration failure doesn't block the already-recorded check-in
      setRegisterDone(true);
    }
  }

  return (
    <div className="min-h-screen bg-surface-app flex items-center justify-center px-5">
      <div className="bg-surface border border-line rounded-2xl shadow-md p-8 w-full max-w-sm text-center">
        <div className="text-2xl font-display font-extrabold text-primary mb-1">FUWA AMS</div>
        <div className="text-sm text-ink-400 mb-6">Chấm công từ xa</div>

        {(status === 'idle' || status === 'error') && (
          <Button variant="primary" size="lg" onClick={handleCheckin}>Chấm công</Button>
        )}
        {status === 'loading' && <div className="text-sm text-ink-400">Đang xử lý...</div>}
        {status === 'error' && <div className="text-sm text-danger mt-4">{error}</div>}

        {status === 'camera' && (
          <div className="flex flex-col gap-3">
            {/* eslint-disable-next-line jsx-a11y/media-has-caption */}
            <video ref={videoRef} autoPlay playsInline className="w-full rounded-lg bg-black" />
            {!photoBlob && <Button variant="primary" onClick={capturePhoto}>Chụp ảnh</Button>}
            {photoBlob && (
              <div className="flex gap-2">
                <Button variant="secondary" onClick={() => setPhotoBlob(null)}>Chụp lại</Button>
                <Button variant="primary" onClick={submitCheckin}>Gửi</Button>
              </div>
            )}
          </div>
        )}

        {status === 'done' && result && (
          <div className="text-left mt-2">
            <div className="text-sm text-ink-600 mb-2">
              {result.action === 'check_in' ? 'Đã check-in' : 'Đã check-out'}
              {result.matched_location && <> tại <span className="font-semibold">{result.matched_location.name}</span></>}
            </div>
            <div className="text-xs text-ink-400">Giờ vào: {formatTime(result.check_in_time) || '—'}</div>
            <div className="text-xs text-ink-400">Giờ ra: {formatTime(result.check_out_time) || '—'}</div>
            <div className="text-xs text-ink-400 mb-3">Cách địa điểm gần nhất: {result.distance_meters}m</div>

            {result.review_status === 'pending' && !registerDone && (
              <div className="bg-warning-tint text-[#8A6D1A] rounded-lg p-3 text-[13px] mb-3">
                Đã ghi nhận, ngoài bán kính cho phép. HR sẽ xem xét.
                {!registerForm && (
                  <div className="mt-2">
                    <Button variant="secondary" onClick={() => setRegisterForm({ name: '' })}>
                      Đăng ký địa điểm này
                    </Button>
                  </div>
                )}
              </div>
            )}

            {registerForm && !registerDone && (
              <div className="flex flex-col gap-2">
                <Input label="Tên địa điểm" value={registerForm.name} onChange={(e) => setRegisterForm({ name: e.target.value })} />
                <Button variant="primary" onClick={submitRegisterLocation}>Gửi đăng ký</Button>
              </div>
            )}

            {registerDone && <div className="text-[13px] text-success">Đã gửi, chờ HR duyệt.</div>}
          </div>
        )}
      </div>
    </div>
  );
}

export default RemoteCheckin;
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npx vitest run src/pages/RemoteCheckin.test.jsx`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
git add frontend/src/pages/RemoteCheckin.jsx frontend/src/pages/RemoteCheckin.test.jsx
git commit -m "feat: add mandatory selfie capture + pending-review register-location flow to remote check-in"
```

---

# Task 9: Dashboard pending-review banner

**Files:**
- Modify: `frontend/src/pages/Dashboard.jsx`
- Modify: `frontend/src/pages/Dashboard.test.jsx`

**Interfaces:**
- Consumes: `data.stats.pending_review_count` (Task 5)

- [ ] **Step 1: Modify `frontend/src/pages/Dashboard.test.jsx`**

The file mocks `../api/dashboard`'s `getDashboardSummary` (consumed by the real `useDashboardSummary` hook, which is not mocked) and defines a module-level `SAMPLE` fixture. Add `pending_review_count: 0` to `SAMPLE.stats` so the 4 existing tests keep passing unchanged:

```javascript
const SAMPLE = {
  date: '2026-07-22',
  stats: { total_employees: 42, on_time: 31, late: 9, remote: 3, absent: 2, late_no_checkin: 0, pending_review_count: 0 },
  recent_checkins: [
    { employee_id: 'e1', full_name: 'Nguyen Van A', department: 'IT', check_in_time: '2026-07-22T08:20:00+07:00', status: 'on_time', type: 'onsite' },
  ],
  shifts_today: [{ name: 'Ca hành chính', start: '08:30', end: '17:30', count: 40 }],
  by_department: [{ department: 'IT', count: 10 }],
};
```

Then append a new test inside the `describe('Dashboard', ...)` block:

```javascript
  it('shows a pending-review banner when pending_review_count is greater than 0', async () => {
    getDashboardSummary.mockResolvedValue({ ...SAMPLE, stats: { ...SAMPLE.stats, pending_review_count: 3 } });
    render(<Dashboard />);
    expect(await screen.findByText(/3 chấm công remote đang chờ duyệt/)).toBeInTheDocument();
  });

  it('does not show the pending-review banner when count is 0', async () => {
    getDashboardSummary.mockResolvedValue(SAMPLE);
    render(<Dashboard />);
    await screen.findByText('42');
    expect(screen.queryByText(/chờ duyệt/)).not.toBeInTheDocument();
  });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/pages/Dashboard.test.jsx -t pending-review`
Expected: FAIL — text not found

- [ ] **Step 3: Modify `frontend/src/pages/Dashboard.jsx`** — add the second banner right after the existing `late_no_checkin` banner

```javascript
      {data.stats.late_no_checkin > 0 && (
        <div className="bg-warning-tint text-[#8A6D1A] rounded-xl px-4 py-3 mb-6 text-[13.5px] font-semibold flex items-center gap-2">
          <AlertTriangle size={16} className="shrink-0" />
          {data.stats.late_no_checkin} nhân viên chưa chấm công quá 30 phút vào ca
        </div>
      )}

      {data.stats.pending_review_count > 0 && (
        <a
          href="/attendance"
          className="block bg-warning-tint text-[#8A6D1A] rounded-xl px-4 py-3 mb-6 text-[13.5px] font-semibold flex items-center gap-2"
        >
          <AlertTriangle size={16} className="shrink-0" />
          {data.stats.pending_review_count} chấm công remote đang chờ duyệt
        </a>
      )}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npx vitest run src/pages/Dashboard.test.jsx`
Expected: all pass

- [ ] **Step 5: Commit**

```bash
git add frontend/src/pages/Dashboard.jsx frontend/src/pages/Dashboard.test.jsx
git commit -m "feat: add pending remote check-in review banner to Dashboard"
```

---

# Task 10: `AttendanceDaily.jsx` + `AttendanceDetailModal.jsx` — review badge, photos, approve/reject

**Files:**
- Modify: `frontend/src/pages/AttendanceDaily.jsx`
- Modify: `frontend/src/components/AttendanceDetailModal.jsx`
- Modify: `frontend/src/pages/AttendanceDaily.test.jsx`
- Modify: `frontend/src/components/AttendanceDetailModal.test.jsx`

**Interfaces:**
- Consumes: `patchAttendanceReview` (Task 6), `review_status`/`check_in_photo_url`/`check_out_photo_url` fields (Task 4)

- [ ] **Step 1: Write the failing test — append to `frontend/src/components/AttendanceDetailModal.test.jsx`**

```javascript
it('shows selfie photos and review actions when review_status is pending', async () => {
  const onReview = vi.fn();
  render(
    <AttendanceDetailModal
      open
      detail={{
        id: 'r1',
        employee: { full_name: 'A' },
        shift: { name: 'Ca 1' },
        check_in_time: '2026-07-27T01:00:00+00:00',
        check_out_time: null,
        note: '',
        location: null,
        type: 'remote',
        review_status: 'pending',
        check_in_photo_url: '/uploads/attendance-selfies/a.jpg',
        check_out_photo_url: null,
      }}
      onClose={() => {}}
      onSave={() => {}}
      onReview={onReview}
      saveError=""
    />
  );

  expect(screen.getByAltText('Selfie check-in')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'Duyệt' }));
  expect(onReview).toHaveBeenCalledWith('r1', 'approved');
});
```

`frontend/src/components/AttendanceDetailModal.test.jsx` already imports `render, screen, fireEvent, waitFor` from `@testing-library/react` at the top of the file, so no import changes are needed.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/components/AttendanceDetailModal.test.jsx`
Expected: FAIL — `getByAltText` finds nothing, no `onReview` prop consumed

- [ ] **Step 3: Modify `frontend/src/components/AttendanceDetailModal.jsx`** — add photos + review actions, right before the closing `{saveError && ...}` line

```javascript
function AttendanceDetailModal({ open, detail, onClose, onSave, onReview, saveError }) {
```

Insert before `{saveError && <div className="text-[13px] text-danger">{saveError}</div>}`:

```javascript
          {detail.type === 'remote' && (detail.check_in_photo_url || detail.check_out_photo_url) && (
            <div className="flex gap-3">
              {detail.check_in_photo_url && (
                <img src={detail.check_in_photo_url} alt="Selfie check-in" className="w-20 h-20 object-cover rounded-lg border border-line" />
              )}
              {detail.check_out_photo_url && (
                <img src={detail.check_out_photo_url} alt="Selfie check-out" className="w-20 h-20 object-cover rounded-lg border border-line" />
              )}
            </div>
          )}
          {detail.review_status === 'pending' && (
            <div className="flex gap-2">
              <Button variant="primary" onClick={() => onReview(detail.id, 'approved')}>Duyệt</Button>
              <Button variant="secondary" onClick={() => onReview(detail.id, 'rejected')}>Từ chối</Button>
            </div>
          )}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npx vitest run src/components/AttendanceDetailModal.test.jsx`
Expected: all pass

- [ ] **Step 5: Modify `frontend/src/pages/AttendanceDaily.test.jsx`**

Add `patchAttendanceReview: vi.fn()` to the existing `vi.mock('../api/attendance', () => ({ ... }))` block (alongside `getDailyAttendance`, `postManualAttendance`, `getAttendanceDetail`, `patchAttendanceRecord`), and add `patchAttendanceReview` to the matching `import { ... } from '../api/attendance';` line right below it.

Then append this test inside the `describe('AttendanceDaily', ...)` block (this test overrides `getDailyAttendance`'s `beforeEach` default with its own remote/pending row — the same per-test override pattern the file's `postManualAttendance.mockResolvedValue(...)` test already uses):

```javascript
  it('shows a review-status badge for remote rows and calls patchAttendanceReview on approve', async () => {
    getDailyAttendance.mockResolvedValue({
      rows: [
        { id: 'r3', employee: { id: 'e3', full_name: 'Remote Emp', department: 'IT' }, shift: { name: 'Ca sáng', start_time: '08:00' }, date: '2026-07-22', check_in_time: '2026-07-22T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'remote', review_status: 'pending' },
      ],
      meta: { total: 1, page: 1, per_page: 50 },
    });
    getAttendanceDetail.mockResolvedValue({
      id: 'r3', employee: { id: 'e3', full_name: 'Remote Emp' }, shift: { name: 'Ca sáng', start_time: '08:00', end_time: '17:00' },
      date: '2026-07-22', check_in_time: '2026-07-22T01:10:00+00:00', check_out_time: null, status: 'incomplete', type: 'remote',
      device: null, note: '', location: null, review_status: 'pending', check_in_photo_url: null, check_out_photo_url: null,
    });
    patchAttendanceReview.mockResolvedValue({ review_status: 'approved' });

    render(<AttendanceDaily />);
    expect(await screen.findByText('Chờ duyệt')).toBeInTheDocument();

    fireEvent.click(screen.getByText('Remote Emp'));
    fireEvent.click(await screen.findByRole('button', { name: 'Duyệt' }));

    await waitFor(() => expect(patchAttendanceReview).toHaveBeenCalledWith('r3', 'approved'));
  });
```

- [ ] **Step 6: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/pages/AttendanceDaily.test.jsx -t review-status`
Expected: FAIL — no "Chờ duyệt" badge rendered, `onReview` not wired

- [ ] **Step 7: Modify `frontend/src/pages/AttendanceDaily.jsx`**

Replace the import line:
```javascript
import { postManualAttendance, getAttendanceDetail, patchAttendanceRecord } from '../api/attendance';
```
with:
```javascript
import { postManualAttendance, getAttendanceDetail, patchAttendanceRecord, patchAttendanceReview } from '../api/attendance';
```

Add a review-status badge column to the `Table` `columns` array, right after the `type` column (last column in the array):
```javascript
          { key: 'type', label: 'Loại', render: (r) => (r.type === 'remote' ? <span className="inline-flex items-center gap-1"><MapPin size={13} /> Remote</span> : r.type ? 'Onsite' : '—') },
          {
            key: 'review_status',
            label: 'Duyệt',
            render: (r) =>
              r.review_status ? (
                <Badge tone={r.review_status === 'approved' ? 'success' : r.review_status === 'rejected' ? 'danger' : 'warning'}>
                  {{ approved: 'Đã duyệt', rejected: 'Từ chối', pending: 'Chờ duyệt' }[r.review_status]}
                </Badge>
              ) : null,
          },
```

Add a `handleReview` function right after `closeDetail`:
```javascript
  async function handleReview(recordId, reviewStatus) {
    await patchAttendanceReview(recordId, reviewStatus);
    const d = await getAttendanceDetail(recordId);
    setDetail(d);
    refetch();
  }
```

Replace the `<AttendanceDetailModal ... />` usage:
```javascript
      <AttendanceDetailModal
        open={!!selectedId && !!detail}
        detail={detail}
        onClose={closeDetail}
        onSave={saveDetail}
        saveError={detailSaveError}
      />
```
with:
```javascript
      <AttendanceDetailModal
        open={!!selectedId && !!detail}
        detail={detail}
        onClose={closeDetail}
        onSave={saveDetail}
        onReview={handleReview}
        saveError={detailSaveError}
      />
```

- [ ] **Step 8: Run test to verify it passes**

Run: `cd frontend && npx vitest run src/pages/AttendanceDaily.test.jsx src/components/AttendanceDetailModal.test.jsx`
Expected: all pass

- [ ] **Step 9: Commit**

```bash
git add frontend/src/pages/AttendanceDaily.jsx frontend/src/components/AttendanceDetailModal.jsx frontend/src/pages/AttendanceDaily.test.jsx frontend/src/components/AttendanceDetailModal.test.jsx
git commit -m "feat: show review status/selfies + approve-reject actions in attendance daily log"
```

---

# Final check

- [ ] Run full backend suite: `cd backend && .venv312/Scripts/python.exe -m pytest -v` — all pass, no regressions in unrelated modules (kiosk, biometric enrollment, reports, etc.)
- [ ] Run full frontend suite: `cd frontend && npx vitest run` — all pass
- [ ] Manually verify camera/GPS on a real phone against a running backend (deferred per user — PC has no camera). This is the one item this plan cannot verify via automated tests; flag it explicitly rather than claiming it works.

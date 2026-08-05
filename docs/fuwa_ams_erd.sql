-- =============================================================================
--  FUWA ATTENDANCE MANAGEMENT SYSTEM
--  Database Schema — ERD.sql
--  Version  : 1.0
--  Target   : PostgreSQL 16
--  Author   : Nguyễn Phan Anh Minh — PM & Dev Lead
--  Date     : 07/2026
-- =============================================================================
--
--  TABLE ORDER (dependency-safe):
--    1.  companies
--    2.  offices
--    3.  shifts
--    4.  departments          (manager_id FK added AFTER employees)
--    5.  employees
--    6.  ALTER departments    (add FK manager_id → employees)
--    7.  devices
--    8.  device_events
--    9.  device_commands
--   10.  attendance_records
--   11.  checkin_locations    (added 2026-07-27, xem docs/decisions.md)
--   12.  leave_types          (added 2026-07-28, xem docs/decisions.md)
--   13.  leave_allocations    (added 2026-07-28, xem docs/decisions.md)
--   14.  leave_requests       (added 2026-07-28, xem docs/decisions.md)
--   15.  holidays             (added 2026-07-28, xem docs/decisions.md)
--   16.  kiosk_tokens
--   17.  visitor_logs         (added 2026-07-18, xem docs/decisions.md gap #2)
--   18.  integration_events   (added 2026-08-05, xem docs/decisions.md)
--   19.  integration_clients  (added 2026-08-05, xem docs/decisions.md)
--   20.  refresh_tokens
--   21.  audit_logs
--   22.  INDEXES
--   23.  TRIGGERS             (auto-update updated_at + integration_events outbox)
--   24.  SECURITY             (revoke quyền nguy hiểm trên audit_logs)
--   25.  SEED DATA
--   26.  VALIDATION QUERIES
--
-- =============================================================================


-- ─── EXTENSIONS ───────────────────────────────────────────────────────────────

CREATE EXTENSION IF NOT EXISTS "pgcrypto";   -- gen_random_uuid()
CREATE EXTENSION IF NOT EXISTS "unaccent";   -- full-text search không dấu (optional)


-- ─── HELPER FUNCTION: auto-update updated_at ─────────────────────────────────

CREATE OR REPLACE FUNCTION fn_set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;


-- =============================================================================
--  1. COMPANIES
--  Thông tin công ty khách hàng. Mỗi installation = 1 bản ghi duy nhất.
-- =============================================================================

CREATE TABLE companies (
    id                      UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    name                    VARCHAR(255) NOT NULL,
    address                 TEXT,
    logo_url                TEXT,
    timezone                VARCHAR(50)  NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
    gps_radius_meters       INTEGER      NOT NULL DEFAULT 100
                                         CHECK (gps_radius_meters > 0),
    default_work_days       INTEGER[]    NOT NULL DEFAULT '{1,2,3,4,5}',
    default_start_time      TIME         NOT NULL DEFAULT '08:30',
    default_end_time        TIME         NOT NULL DEFAULT '17:30',
    default_tolerance_min   INTEGER      NOT NULL DEFAULT 10
                                         CHECK (default_tolerance_min >= 0),
    created_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  companies                    IS 'Thông tin công ty khách hàng. 1 installation = 1 record.';
COMMENT ON COLUMN companies.gps_radius_meters  IS 'Bán kính GPS mặc định (mét) cho tất cả cơ sở, có thể override per-office.';
COMMENT ON COLUMN companies.default_work_days  IS '1=T2, 2=T3, 3=T4, 4=T5, 5=T6, 6=T7, 7=CN';
COMMENT ON COLUMN companies.default_tolerance_min IS 'Phút cho phép trễ mặc định khi tạo ca mới.';


-- =============================================================================
--  2. OFFICES
--  Cơ sở vật lý của công ty. Mỗi cơ sở có tọa độ GPS riêng.
-- =============================================================================

CREATE TABLE offices (
    id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    name                VARCHAR(255) NOT NULL,
    address             TEXT,
    latitude            DECIMAL(10,8),
    longitude           DECIMAL(11,8),
    gps_radius_meters   INTEGER      CHECK (gps_radius_meters > 0),
    is_active           BOOLEAN      NOT NULL DEFAULT true,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  offices                   IS 'Cơ sở vật lý. GPS radius per-office overrides company default.';
COMMENT ON COLUMN offices.latitude          IS 'Vĩ độ GPS (VD: 16.0678). NULL nếu chưa cấu hình GPS.';
COMMENT ON COLUMN offices.longitude         IS 'Kinh độ GPS (VD: 108.2208). NULL nếu chưa cấu hình GPS.';
COMMENT ON COLUMN offices.gps_radius_meters IS 'NULL = dùng company.gps_radius_meters. Số cụ thể = override.';


-- =============================================================================
--  3. SHIFTS
--  Ca làm việc. 1 ca = 1 khoảng thời gian làm việc chuẩn.
-- =============================================================================

CREATE TABLE shifts (
    id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    name                VARCHAR(100) NOT NULL,
    start_time          TIME         NOT NULL,
    end_time            TIME         NOT NULL,
    tolerance_minutes   INTEGER      NOT NULL DEFAULT 10
                                     CHECK (tolerance_minutes >= 0),
    working_days        INTEGER[]    NOT NULL DEFAULT '{1,2,3,4,5}',
    is_overnight        BOOLEAN      NOT NULL DEFAULT false,
    is_default          BOOLEAN      NOT NULL DEFAULT false,
    is_active           BOOLEAN      NOT NULL DEFAULT true,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_shift_times CHECK (
        is_overnight = true
        OR end_time > start_time
    )
);

COMMENT ON TABLE  shifts              IS 'Ca làm việc. Nhân viên được gán 1 ca mặc định.';
COMMENT ON COLUMN shifts.tolerance_minutes IS 'Deadline check-in = start_time + tolerance_minutes';
COMMENT ON COLUMN shifts.working_days      IS '1=T2..5=T6..7=CN. Array ngày trong tuần áp dụng ca.';
COMMENT ON COLUMN shifts.is_overnight      IS 'Ca qua đêm: end_time < start_time (VD: 20:00→08:00). Bật để skip time check.';
COMMENT ON COLUMN shifts.is_default        IS 'Chỉ có 1 ca is_default=true tại một thời điểm (enforce bằng partial unique index).';

-- Partial unique index: chỉ có 1 ca mặc định
CREATE UNIQUE INDEX uq_shifts_single_default
    ON shifts (is_default)
    WHERE is_default = true;


-- =============================================================================
--  4. DEPARTMENTS
--  Phòng ban. manager_id FK sẽ được thêm SAU khi tạo bảng employees.
-- =============================================================================

CREATE TABLE departments (
    id          UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(255) NOT NULL,
    manager_id  UUID,           -- FK → employees.id (added after employees)
    is_active   BOOLEAN      NOT NULL DEFAULT true,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  departments            IS 'Phòng ban công ty. manager_id nullable để tránh circular FK khi tạo.';
COMMENT ON COLUMN departments.manager_id IS 'Trưởng phòng. Nullable. FK thêm sau bằng ALTER TABLE.';


-- =============================================================================
--  5. EMPLOYEES
--  Nhân viên + tài khoản đăng nhập. Bảng trung tâm của hệ thống.
-- =============================================================================

CREATE TABLE employees (
    id              UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    department_id   UUID         REFERENCES departments(id) ON DELETE SET NULL,
    office_id       UUID         REFERENCES offices(id)     ON DELETE SET NULL,
    shift_id        UUID         REFERENCES shifts(id)      ON DELETE SET NULL,
    full_name       VARCHAR(255) NOT NULL,
    email           VARCHAR(255) NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    role            VARCHAR(20)  NOT NULL,
    job_title       VARCHAR(255),
    employee_code   VARCHAR(50),
    device_user_id  VARCHAR(50),
    phone           VARCHAR(20),
    allow_remote    BOOLEAN      NOT NULL DEFAULT false,
    photo_url       TEXT,
    is_active       BOOLEAN      NOT NULL DEFAULT true,
    last_login_at   TIMESTAMPTZ,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    attention_note                 TEXT,
    attention_note_acknowledged_at TIMESTAMPTZ,
    fingerprint_enrolled_at        TIMESTAMPTZ,
    face_enrolled_at               TIMESTAMPTZ,

    CONSTRAINT uq_employees_email          UNIQUE (email),
    CONSTRAINT uq_employees_device_user_id UNIQUE (device_user_id),
    CONSTRAINT uq_employees_code           UNIQUE (employee_code),
    CONSTRAINT chk_employees_role          CHECK (role IN ('DIRECTOR', 'HR', 'EMPLOYEE', 'GUARD')),
    CONSTRAINT chk_employees_email_format  CHECK (email ~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')
);

COMMENT ON TABLE  employees                IS 'Nhân viên. Vừa là user account (email/password) vừa là hồ sơ nhân sự.';
COMMENT ON COLUMN employees.role           IS 'DIRECTOR: toàn quyền | HR: quản lý nhân sự | EMPLOYEE: xem cá nhân | GUARD: kiosk only';
COMMENT ON COLUMN employees.device_user_id IS 'User ID trên thiết bị ZKTeco. Dùng để map ATTLOG event → employee.';
COMMENT ON COLUMN employees.employee_code  IS 'Mã nhân viên nội bộ (NV001...). Nullable, unique khi có.';
COMMENT ON COLUMN employees.password_hash  IS 'bcrypt hash, cost factor 12. Không lưu plain text.';
COMMENT ON COLUMN employees.allow_remote   IS 'Cho phép chấm công GPS. Server validate tọa độ, không trust client.';
COMMENT ON COLUMN employees.attention_note IS 'Ghi chú nhắc nhở hành chính hiển thị cho bảo vệ tại kiosk khi NV chấm công (KIOSK-03, thêm 2026-07-25, xem docs/decisions.md) — không phải cảnh báo kỷ luật/an ninh.';
COMMENT ON COLUMN employees.attention_note_acknowledged_at IS 'NULL = ghi chú đang chờ hiện ở kiosk (chưa từng hiện từ lần đặt/sửa gần nhất). Set = NOW() ngay khi ghi chú được trả về trong 1 response tới kiosk lần đầu tiên.';
COMMENT ON COLUMN employees.fingerprint_enrolled_at IS 'Thời điểm NV hoàn tất đăng ký vân tay tại thiết bị gần nhất (DEV-09, thêm 2026-07-25, xem docs/decisions.md). NULL = chưa đăng ký. Không lưu template vân tay -- máy chấm công là nơi lưu trữ/đối chiếu duy nhất.';
COMMENT ON COLUMN employees.face_enrolled_at IS 'Thời điểm NV hoàn tất đăng ký khuôn mặt tại thiết bị gần nhất (DEV-09, thêm 2026-07-25, xem docs/decisions.md). NULL = chưa đăng ký. Không lưu template khuôn mặt.';


-- =============================================================================
--  6. ALTER DEPARTMENTS — Thêm FK manager_id sau khi employees đã tồn tại
-- =============================================================================

ALTER TABLE departments
    ADD CONSTRAINT fk_departments_manager
    FOREIGN KEY (manager_id)
    REFERENCES employees(id)
    ON DELETE SET NULL;


-- =============================================================================
--  7. DEVICES
--  Thiết bị ZKTeco. Mỗi thiết bị có token riêng cho ADMS authentication.
-- =============================================================================

CREATE TABLE devices (
    id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    office_id           UUID         REFERENCES offices(id) ON DELETE SET NULL,
    name                VARCHAR(100) NOT NULL,
    serial_number       VARCHAR(50)  NOT NULL,
    device_token        VARCHAR(64)  NOT NULL,
    ip_address          INET,
    port                INTEGER      NOT NULL DEFAULT 4370
                                     CHECK (port BETWEEN 1 AND 65535),
    comm_key            INTEGER      NOT NULL DEFAULT 0,
    firmware_version    VARCHAR(50),
    last_attlog_stamp   INTEGER      NOT NULL DEFAULT 0
                                     CHECK (last_attlog_stamp >= 0),
    last_online_at      TIMESTAMPTZ,
    is_active           BOOLEAN      NOT NULL DEFAULT true,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_devices_serial UNIQUE (serial_number),
    CONSTRAINT uq_devices_token  UNIQUE (device_token)
);

COMMENT ON TABLE  devices                  IS 'Thiết bị ZKTeco được quản lý. Mỗi thiết bị có device_token riêng.';
COMMENT ON COLUMN devices.serial_number    IS 'Serial number trên nhãn vật lý hoặc menu thiết bị.';
COMMENT ON COLUMN devices.device_token     IS 'Token xác thực ADMS push event (UUID v4, server tạo). Gửi qua query ?SN= hoặc header.';
COMMENT ON COLUMN devices.last_attlog_stamp IS 'Timestamp mốc đồng bộ ATTLOG. Trả về trong handshake để tránh re-sync toàn bộ.';
COMMENT ON COLUMN devices.last_online_at   IS 'NULL = chưa kết nối lần nào. Status "Online" nếu < 2 phút trước.';
COMMENT ON COLUMN devices.comm_key         IS '"Mã số kết nối"/comm key của giao thức TCP/SDK (cổng 4370). 0 = không mật khẩu.';


-- =============================================================================
--  8. DEVICE_EVENTS
--  Raw event từ ZKTeco ATTLOG. Lưu nguyên vẹn để audit và re-process.
--  KHÔNG BAO GIỜ xóa. Archive sang cold storage sau 90 ngày nếu cần.
-- =============================================================================

CREATE TABLE device_events (
    id               UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    device_id        UUID         NOT NULL REFERENCES devices(id) ON DELETE RESTRICT,
    device_user_id   VARCHAR(50)  NOT NULL,
    event_type       VARCHAR(30)  NOT NULL,
    event_time       TIMESTAMPTZ  NOT NULL,
    verify_mode      VARCHAR(20),
    raw_payload      JSONB        NOT NULL,
    processed        BOOLEAN      NOT NULL DEFAULT false,
    processed_at     TIMESTAMPTZ,
    error            TEXT,
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_device_events_type CHECK (
        event_type IN ('checkin', 'checkout', 'access_denied', 'device_online', 'device_offline')
    ),
    CONSTRAINT chk_device_events_verify CHECK (
        verify_mode IS NULL
        OR verify_mode IN ('face', 'fingerprint', 'card', 'password', 'unknown')
    )
);

COMMENT ON TABLE  device_events                IS 'Raw ATTLOG event từ ZKTeco. Source of truth cho hardware events.';
COMMENT ON COLUMN device_events.device_user_id IS 'User ID từ ATTLOG line. Chưa resolved → employee.';
COMMENT ON COLUMN device_events.raw_payload    IS 'Toàn bộ JSON của ATTLOG record để debug.';
COMMENT ON COLUMN device_events.processed      IS 'false = chờ RQ Worker xử lý. true = đã tạo attendance_record.';
COMMENT ON COLUMN device_events.error          IS 'Lý do thất bại nếu processed=true nhưng không tạo được attendance_record.';


-- =============================================================================
--  9. DEVICE_COMMANDS
--  Command queue server → device. Device nhận qua heartbeat getrequest.
--  PRIMARY KEY là SERIAL INTEGER vì ADMS protocol yêu cầu CommandID là số.
-- =============================================================================

CREATE TABLE device_commands (
    id            SERIAL       PRIMARY KEY,   -- ADMS CommandID phải là INTEGER
    device_id     UUID         NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
    command_text  TEXT         NOT NULL,
    status        VARCHAR(20)  NOT NULL DEFAULT 'pending',
    result_code   INTEGER,
    result_text   TEXT,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    sent_at       TIMESTAMPTZ,
    completed_at  TIMESTAMPTZ,

    CONSTRAINT chk_device_commands_status CHECK (
        status IN ('pending', 'sent', 'done', 'error')
    )
);

COMMENT ON TABLE  device_commands              IS 'Command queue server→device. Device nhận command qua heartbeat. Lifecycle: pending→sent→done|error.';
COMMENT ON COLUMN device_commands.id           IS 'SERIAL INTEGER (không phải UUID) vì ADMS protocol cần CommandID là số nguyên.';
COMMENT ON COLUMN device_commands.command_text IS 'VD: DATE TIME:2026-07-17 08:30:00 | DATA SETUP User Pin=12345\\tName=...';
COMMENT ON COLUMN device_commands.result_code  IS '0 = thành công, khác 0 = lỗi (trả về từ device).';


-- =============================================================================
-- 10. ATTENDANCE_RECORDS
--  Kết quả chấm công đã xử lý. Nguồn dữ liệu cho báo cáo và dashboard.
--  FINAL STATE — không bao giờ xóa, chỉ sửa (có audit log).
-- =============================================================================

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

-- =============================================================================
-- 12. LEAVE_TYPES  (added 2026-07-28, xem docs/decisions.md)
--  Loại ngày nghỉ do HR/Director tự cấu hình (Nghỉ phép năm, Nghỉ ốm...).
--  Không có accrual/duyệt-2-cấp -- chỉ 1 cờ requires_allocation quyết định
--  loại đó có bị kiểm tra số dư leave_allocations hay không.
-- =============================================================================

CREATE TABLE leave_types (
    id                    UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    name                  VARCHAR(255) NOT NULL,
    color                 VARCHAR(20)  NOT NULL,
    requires_allocation   BOOLEAN      NOT NULL DEFAULT true,
    is_active             BOOLEAN      NOT NULL DEFAULT true,
    created_at            TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  leave_types                       IS 'Loại ngày nghỉ tự cấu hình. Xoá = is_active=false (soft delete).';
COMMENT ON COLUMN leave_types.requires_allocation    IS 'true: phải có đủ leave_allocations mới gửi được đơn. false: không kiểm tra số dư (VD nghỉ ốm, nghỉ không lương).';


-- =============================================================================
-- 13. LEAVE_ALLOCATIONS  (added 2026-07-28, xem docs/decisions.md)
--  Số ngày nghỉ HR/Director cấp tay cho từng nhân viên, theo từng loại nghỉ.
-- =============================================================================

CREATE TABLE leave_allocations (
    id             UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id    UUID          NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    leave_type_id  UUID          NOT NULL REFERENCES leave_types(id) ON DELETE RESTRICT,
    days_granted   DECIMAL(5,1)  NOT NULL,
    valid_from     DATE          NOT NULL,
    valid_to       DATE          NOT NULL,
    note           TEXT,
    created_by     UUID          REFERENCES employees(id) ON DELETE SET NULL,
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_leave_allocations_days  CHECK (days_granted > 0),
    CONSTRAINT chk_leave_allocations_dates CHECK (valid_to >= valid_from)
);

COMMENT ON TABLE  leave_allocations            IS 'Ngày nghỉ đã cấp tay. Số dư còn lại = tổng days_granted (còn hiệu lực) trừ tổng days_count các đơn pending/approved cùng loại.';
COMMENT ON COLUMN leave_allocations.created_by IS 'HR/Director đã cấp. NULL nếu người cấp bị xoá sau đó.';


-- =============================================================================
-- 14. LEAVE_REQUESTS  (added 2026-07-28, xem docs/decisions.md)
--  Đơn xin nghỉ phép. Duyệt 1 cấp (HR/Director), không có accrual.
-- =============================================================================

CREATE TABLE leave_requests (
    id             UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id    UUID          NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    leave_type_id  UUID          NOT NULL REFERENCES leave_types(id) ON DELETE RESTRICT,
    date_from      DATE          NOT NULL,
    date_to        DATE          NOT NULL,
    half_day       VARCHAR(10),
    days_count     DECIMAL(5,1)  NOT NULL,
    reason         TEXT,
    status         VARCHAR(20)   NOT NULL DEFAULT 'pending',
    reviewed_by    UUID          REFERENCES employees(id) ON DELETE SET NULL,
    reviewed_at    TIMESTAMPTZ,
    created_by     UUID          NOT NULL REFERENCES employees(id) ON DELETE RESTRICT,
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_leave_requests_dates    CHECK (date_to >= date_from),
    CONSTRAINT chk_leave_requests_half_day CHECK (half_day IS NULL OR half_day IN ('morning', 'afternoon')),
    CONSTRAINT chk_leave_requests_status   CHECK (status IN ('pending', 'approved', 'rejected'))
);

CREATE INDEX idx_leave_requests_employee_status ON leave_requests (employee_id, status);
CREATE INDEX idx_leave_requests_dates           ON leave_requests (date_from, date_to);

COMMENT ON TABLE  leave_requests            IS 'Đơn xin nghỉ phép. half_day chỉ có giá trị khi date_from = date_to.';
COMMENT ON COLUMN leave_requests.created_by IS 'Ai tạo đơn -- khác employee_id nếu HR/Director tạo hộ nhân viên khác.';
COMMENT ON COLUMN leave_requests.days_count IS 'Tự tính: (date_to - date_from + 1) ngày, hoặc 0.5 nếu half_day khác NULL.';


-- =============================================================================
-- 15. HOLIDAYS  (added 2026-07-28, xem docs/decisions.md)
--  Ngày lễ công ty -- áp dụng cho mọi nhân viên, không trừ vào leave_allocations.
-- =============================================================================

CREATE TABLE holidays (
    id          UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(255) NOT NULL,
    date_from   DATE         NOT NULL,
    date_to     DATE         NOT NULL,
    is_active   BOOLEAN      NOT NULL DEFAULT true,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_holidays_dates CHECK (date_to >= date_from)
);

COMMENT ON TABLE holidays IS 'Ngày lễ công ty (có thể nhiều ngày liên tiếp, VD nghỉ Tết). Xoá = is_active=false.';

-- =============================================================================
-- 16. KIOSK_TOKENS
--  Token màn hình bảo vệ tại cổng. Không hết hạn. IT Admin tạo 1 lần.
-- =============================================================================

CREATE TABLE kiosk_tokens (
    id            UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    token         VARCHAR(64)  NOT NULL,
    device_id     UUID         REFERENCES devices(id)   ON DELETE SET NULL,
    office_id     UUID         REFERENCES offices(id)   ON DELETE SET NULL,
    created_by    UUID         NOT NULL REFERENCES employees(id) ON DELETE RESTRICT,
    last_used_at  TIMESTAMPTZ,
    is_active     BOOLEAN      NOT NULL DEFAULT true,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_kiosk_tokens_token UNIQUE (token)
);

COMMENT ON TABLE  kiosk_tokens              IS 'Token cho màn hình bảo vệ. Lưu trong cookie HttpOnly, không expire.';
COMMENT ON COLUMN kiosk_tokens.token        IS 'UUID v4 raw. Gửi trong cookie fuwa_kiosk_token.';
COMMENT ON COLUMN kiosk_tokens.device_id    IS 'Thiết bị ZKTeco mà kiosk screen này monitor.';
COMMENT ON COLUMN kiosk_tokens.last_used_at IS 'Cập nhật mỗi lần kiosk gọi API. Dùng để phát hiện idle.';


-- =============================================================================
-- 17. VISITOR_LOGS  (added 2026-07-18, xem docs/decisions.md gap #2)
--  Log khách vãng lai đăng ký thủ công tại kiosk. KHÔNG tạo attendance_record.
--  NV quên thẻ dùng luồng khác: bảo vệ chọn NV có sẵn -> tạo attendance_records
--  type='manual' trực tiếp (xác thực bằng kiosk_token), không qua bảng này.
-- =============================================================================

CREATE TABLE visitor_logs (
    id              UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    kiosk_token_id  UUID         REFERENCES kiosk_tokens(id) ON DELETE SET NULL,
    device_id       UUID         REFERENCES devices(id)      ON DELETE SET NULL,
    office_id       UUID         REFERENCES offices(id)      ON DELETE SET NULL,
    visitor_name    VARCHAR(255) NOT NULL,
    id_number       VARCHAR(50),
    vehicle_plate   VARCHAR(20),
    purpose         TEXT,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

COMMENT ON TABLE  visitor_logs                IS 'Khách vãng lai đăng ký tại kiosk. Không liên quan attendance_records.';
COMMENT ON COLUMN visitor_logs.kiosk_token_id IS 'Kiosk nào ghi nhận (thay cho user_id vì GUARD không đăng nhập JWT).';
COMMENT ON COLUMN visitor_logs.id_number      IS 'CCCD/CMND khách, nhập tay bởi bảo vệ.';


-- =============================================================================
-- 18. INTEGRATION_EVENTS  (added 2026-08-05, xem docs/decisions.md)
--  Change-feed outbox cho Fuwa Integration Hub (đối tác ngoài đọc dữ liệu qua
--  GET /api/integration/events, cursor-paginated bằng BIGSERIAL id). Ghi bởi
--  trigger fn_emit_integration_event() gắn trên 5 bảng nghiệp vụ (mục 23.
--  TRIGGERS) -- application code không bao giờ INSERT trực tiếp vào bảng này.
-- =============================================================================

CREATE TABLE integration_events (
    id           BIGSERIAL    PRIMARY KEY,
    entity_type  VARCHAR(30)  NOT NULL,
    entity_id    UUID         NOT NULL,
    action       VARCHAR(10)  NOT NULL,
    payload      JSONB        NOT NULL,
    occurred_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_integration_events_entity_type CHECK (
        entity_type IN ('attendance_record','employee','department','office','shift')
    ),
    CONSTRAINT chk_integration_events_action CHECK (action IN ('insert','update'))
);

CREATE INDEX idx_integration_events_occurred_at ON integration_events (occurred_at);

COMMENT ON TABLE  integration_events             IS 'Outbox change-feed cho Fuwa Integration Hub. id (BIGSERIAL) là cursor cho GET /api/integration/events?after_id=. Chỉ INSERT (từ trigger) -- không bao giờ UPDATE/DELETE dòng đã ghi.';
COMMENT ON COLUMN integration_events.payload     IS 'to_jsonb(NEW) của bảng nguồn tại thời điểm insert/update, trừ password_hash khi entity_type=employee -- xem fn_emit_integration_event() (mục 23) và docs/decisions.md 2026-08-05 [backend, security].';
COMMENT ON COLUMN integration_events.occurred_at IS 'Thời điểm trigger ghi event -- cùng transaction với business write nên trùng thời điểm row nguồn được tạo/sửa.';


-- =============================================================================
-- 19. INTEGRATION_CLIENTS  (added 2026-08-05, xem docs/decisions.md)
--  Tài khoản OAuth2 client-credentials cho hệ thống ngoài (Fuwa Integration Hub)
--  gọi GET /api/integration/events. Tách biệt hoàn toàn khỏi employees/JWT
--  đăng nhập người dùng.
-- =============================================================================

CREATE TABLE integration_clients (
    id                  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id           VARCHAR(100) NOT NULL,
    client_secret_hash  VARCHAR(255) NOT NULL,
    name                VARCHAR(255) NOT NULL,
    scopes              TEXT[]       NOT NULL DEFAULT '{hr:read}',
    is_active           BOOLEAN      NOT NULL DEFAULT true,
    last_used_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_integration_clients_client_id UNIQUE (client_id)
);

COMMENT ON TABLE  integration_clients                    IS 'Client OAuth2 client-credentials cho Integration Hub. Tạo qua app/scripts/create_integration_client.py (CLI, in ra client_secret thô đúng 1 lần).';
COMMENT ON COLUMN integration_clients.client_secret_hash IS 'bcrypt hash, cùng CryptContext với employees.password_hash. Không lưu plain text.';
COMMENT ON COLUMN integration_clients.scopes             IS 'Mảng scope OAuth2, hiện chỉ dùng hr:read. get_current_integration_client() trả 403 nếu token thiếu scope hr:read.';
COMMENT ON COLUMN integration_clients.is_active          IS 'false = client bị thu hồi. issue_token() chặn cấp token mới cho client inactive; get_current_integration_client() cũng re-check is_active mỗi request để token đã cấp mất hiệu lực ngay, không cần đợi hết hạn (tối đa integration_token_expire_seconds).';


-- =============================================================================
-- 20. REFRESH_TOKENS
--  JWT Refresh Token store. Lưu để có thể revoke on logout.
-- =============================================================================

CREATE TABLE refresh_tokens (
    id           UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    employee_id  UUID         NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
    token_hash   VARCHAR(255) NOT NULL,
    expires_at   TIMESTAMPTZ  NOT NULL,
    is_revoked   BOOLEAN      NOT NULL DEFAULT false,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    revoked_at   TIMESTAMPTZ,

    CONSTRAINT uq_refresh_tokens_hash UNIQUE (token_hash),
    CONSTRAINT chk_refresh_revoked CHECK (
        (is_revoked = false AND revoked_at IS NULL)
        OR (is_revoked = true AND revoked_at IS NOT NULL)
    )
);

COMMENT ON TABLE  refresh_tokens             IS 'JWT refresh token store. Access token (15p) không lưu, chỉ refresh token.';
COMMENT ON COLUMN refresh_tokens.token_hash  IS 'SHA-256 hash của raw token. Không lưu raw để giảm rủi ro breach.';
COMMENT ON COLUMN refresh_tokens.expires_at  IS 'Hết hạn sau 7 ngày. Cron job cleanup định kỳ.';


-- =============================================================================
-- 21. AUDIT_LOGS
--  Lịch sử thay đổi thủ công attendance_records. Immutable.
--  App user KHÔNG có UPDATE/DELETE privilege trên bảng này.
-- =============================================================================

CREATE TABLE audit_logs (
    id          UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    table_name  VARCHAR(100) NOT NULL,
    record_id   UUID         NOT NULL,
    action      VARCHAR(10)  NOT NULL,
    old_values  JSONB,
    new_values  JSONB,
    changed_by  UUID         REFERENCES employees(id) ON DELETE SET NULL,
    changed_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    ip_address  INET,
    user_agent  TEXT,

    CONSTRAINT chk_audit_action CHECK (
        action IN ('INSERT', 'UPDATE', 'DELETE')
    ),
    CONSTRAINT chk_audit_values CHECK (
        (action = 'INSERT' AND old_values IS NULL)
        OR (action = 'DELETE' AND new_values IS NULL)
        OR action = 'UPDATE'
    )
);

COMMENT ON TABLE  audit_logs           IS 'Immutable audit trail. Revoke UPDATE/DELETE từ app user sau khi tạo.';
COMMENT ON COLUMN audit_logs.record_id IS 'UUID của record bị thay đổi trong table_name.';
COMMENT ON COLUMN audit_logs.old_values IS 'Snapshot trước thay đổi. NULL nếu action=INSERT.';
COMMENT ON COLUMN audit_logs.new_values IS 'Snapshot sau thay đổi. NULL nếu action=DELETE.';


-- =============================================================================
-- 22. INDEXES
-- =============================================================================

-- ── attendance_records ────────────────────────────────────────────────────────
-- Query: calendar view (employee × month), daily log filter by date
CREATE INDEX idx_att_emp_date
    ON attendance_records (employee_id, date DESC);

-- Query: dashboard summary hôm nay, báo cáo filter by date range
CREATE INDEX idx_att_date
    ON attendance_records (date DESC);

-- Query: filter by status on calendar/daily views
CREATE INDEX idx_att_status_date
    ON attendance_records (status, date DESC);

-- Query: monthly report aggregate
CREATE INDEX idx_att_emp_month
    ON attendance_records (employee_id, DATE_TRUNC('month', date));

-- ── device_events ─────────────────────────────────────────────────────────────
-- PARTIAL index — RQ worker query chỉ lấy unprocessed jobs (hot path)
CREATE INDEX idx_devevt_unprocessed
    ON device_events (created_at)
    WHERE processed = false;

-- Query: event log per device, debug
CREATE INDEX idx_devevt_device_time
    ON device_events (device_id, event_time DESC);

-- Query: map device_user_id → employee khi process event
CREATE INDEX idx_devevt_user
    ON device_events (device_user_id);

-- ── employees ─────────────────────────────────────────────────────────────────
-- (email và device_user_id đã có UNIQUE index tự động)

-- Query: filter nhân viên active theo phòng ban
CREATE INDEX idx_emp_active_dept
    ON employees (is_active, department_id);

-- Query: filter nhân viên theo ca
CREATE INDEX idx_emp_shift
    ON employees (shift_id)
    WHERE is_active = true;

-- ── device_commands ───────────────────────────────────────────────────────────
-- PARTIAL index — heartbeat query chỉ lấy pending commands (hot path)
CREATE INDEX idx_devcmd_pending
    ON device_commands (device_id, created_at)
    WHERE status = 'pending';

-- ── devices ───────────────────────────────────────────────────────────────────
-- Query: check online/offline status (last_online_at < NOW() - 2 min)
CREATE INDEX idx_devices_online
    ON devices (last_online_at DESC)
    WHERE is_active = true;

-- ── audit_logs ────────────────────────────────────────────────────────────────
-- Query: xem lịch sử thay đổi của 1 record cụ thể
CREATE INDEX idx_audit_table_record
    ON audit_logs (table_name, record_id);

-- Query: audit log gần nhất
CREATE INDEX idx_audit_changed_at
    ON audit_logs (changed_at DESC);

-- ── refresh_tokens ────────────────────────────────────────────────────────────
-- Query: cleanup expired tokens (cron job)
CREATE INDEX idx_refresh_expires
    ON refresh_tokens (expires_at)
    WHERE is_revoked = false;

-- ── kiosk_tokens ─────────────────────────────────────────────────────────────
-- (token đã có UNIQUE index tự động)

-- ── visitor_logs ─────────────────────────────────────────────────────────────
-- Query: xem lịch sử khách vãng lai gần nhất theo kiosk/thiết bị
CREATE INDEX idx_visitorlog_device_time
    ON visitor_logs (device_id, created_at DESC);

-- =============================================================================
-- 23. TRIGGERS — auto-update updated_at + integration_events outbox
-- =============================================================================

CREATE TRIGGER trg_companies_updated_at
    BEFORE UPDATE ON companies
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();

CREATE TRIGGER trg_offices_updated_at
    BEFORE UPDATE ON offices
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();

CREATE TRIGGER trg_shifts_updated_at
    BEFORE UPDATE ON shifts
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();

CREATE TRIGGER trg_departments_updated_at
    BEFORE UPDATE ON departments
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();

CREATE TRIGGER trg_employees_updated_at
    BEFORE UPDATE ON employees
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();

CREATE TRIGGER trg_devices_updated_at
    BEFORE UPDATE ON devices
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();

CREATE TRIGGER trg_attendance_updated_at
    BEFORE UPDATE ON attendance_records
    FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();

-- ── integration_events outbox (added 2026-08-05, xem docs/decisions.md) ────────
-- Generic trigger: TG_ARGV[0] mang entity_type tương ứng bảng đang gắn. Chạy
-- CÙNG transaction với business write -- cố tình tối giản (to_jsonb + INSERT,
-- không branching) để giảm rủi ro lỗi trigger rollback ngược dữ liệu chấm công
-- thật. Xem docs/superpowers/specs/2026-08-05-integration-hub-attendance-api-design.md
-- mục 2.3 để biết đầy đủ tradeoff.
--
-- password_hash bị loại khỏi payload NGAY TẠI NGUỒN (trigger), không phải ở
-- API layer -- để không thể bị rò rỉ qua bất kỳ consumer nào đọc trực tiếp
-- integration_events sau này, không riêng gì endpoint hiện tại. Xem
-- docs/decisions.md 2026-08-05 [backend, security].

CREATE OR REPLACE FUNCTION fn_emit_integration_event()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO integration_events (entity_type, entity_id, action, payload)
    VALUES (TG_ARGV[0], NEW.id, lower(TG_OP), to_jsonb(NEW) - 'password_hash');
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_emit_integration_event_employees
    AFTER INSERT OR UPDATE ON employees
    FOR EACH ROW EXECUTE FUNCTION fn_emit_integration_event('employee');

CREATE TRIGGER trg_emit_integration_event_departments
    AFTER INSERT OR UPDATE ON departments
    FOR EACH ROW EXECUTE FUNCTION fn_emit_integration_event('department');

CREATE TRIGGER trg_emit_integration_event_offices
    AFTER INSERT OR UPDATE ON offices
    FOR EACH ROW EXECUTE FUNCTION fn_emit_integration_event('office');

CREATE TRIGGER trg_emit_integration_event_shifts
    AFTER INSERT OR UPDATE ON shifts
    FOR EACH ROW EXECUTE FUNCTION fn_emit_integration_event('shift');

CREATE TRIGGER trg_emit_integration_event_attendance_records
    AFTER INSERT OR UPDATE ON attendance_records
    FOR EACH ROW EXECUTE FUNCTION fn_emit_integration_event('attendance_record');


-- =============================================================================
-- 24. SECURITY — Revoke quyền nguy hiểm trên audit_logs
-- =============================================================================

-- Thay 'fuwa_app' bằng username thực tế của application user
-- REVOKE UPDATE, DELETE ON audit_logs FROM fuwa_app;


-- =============================================================================
-- 25. SEED DATA — Dữ liệu ban đầu cho installation mới
-- =============================================================================

-- ─── BƯỚC 1: Company ─────────────────────────────────────────────────────────
-- Thay thế bằng thông tin thực tế của khách hàng khi deploy
INSERT INTO companies (
    name,
    address,
    timezone,
    gps_radius_meters,
    default_work_days,
    default_start_time,
    default_end_time,
    default_tolerance_min
) VALUES (
    'Công ty Cổ phần Mẫu',        -- ← ĐỔI theo khách hàng
    'Đà Nẵng, Việt Nam',           -- ← ĐỔI theo khách hàng
    'Asia/Ho_Chi_Minh',
    100,
    '{1,2,3,4,5}',                 -- T2-T6
    '08:30',
    '17:30',
    10
);

-- ─── BƯỚC 2: Office mặc định ─────────────────────────────────────────────────
INSERT INTO offices (name, address) VALUES
    ('Trụ sở chính', 'Đà Nẵng, Việt Nam');   -- ← ĐỔI theo khách hàng

-- ─── BƯỚC 3: Ca làm mặc định ─────────────────────────────────────────────────
INSERT INTO shifts (name, start_time, end_time, tolerance_minutes, working_days, is_default) VALUES
    ('Ca hành chính', '08:30', '17:30', 10, '{1,2,3,4,5}', true),
    ('Ca sáng',       '08:30', '12:00', 10, '{1,2,3,4,5,6}', false),
    ('Ca chiều',      '13:30', '17:30', 10, '{1,2,3,4,5,6}', false),
    ('Ca tối',        '20:00', '08:00', 15, '{1,2,3,4,5,6,7}', false);

-- Ca tối là ca qua đêm
UPDATE shifts SET is_overnight = true WHERE name = 'Ca tối';

-- ─── BƯỚC 4: Phòng ban mẫu ───────────────────────────────────────────────────
INSERT INTO departments (name) VALUES
    ('Ban Giám đốc'),
    ('Nhân sự'),
    ('Kế toán'),
    ('Kinh doanh'),
    ('IT');

-- ─── BƯỚC 5: Tài khoản DIRECTOR đầu tiên ─────────────────────────────────────
-- ⚠ PASSWORD_HASH bên dưới là hash của 'TempAdmin@2026' với bcrypt cost=12
-- Bắt buộc đổi ngay sau lần đăng nhập đầu tiên!
INSERT INTO employees (
    full_name,
    email,
    password_hash,
    role,
    job_title,
    is_active
) VALUES (
    'Admin Hệ thống',
    'admin@company.com',   -- ← ĐỔI email thực tế
    '$2b$12$PLACEHOLDER_HASH_REPLACE_WITH_REAL_BCRYPT',  -- ← Script seed sẽ tạo
    'DIRECTOR',
    'Giám đốc điều hành',
    true
);

-- NOTE: Trong thực tế, seed admin account qua script Python:
--   docker compose exec backend python -m app.scripts.seed_admin \
--     --name "Họ Tên" --email "admin@company.com" --password "TempPass@2026"


-- =============================================================================
-- 26. VALIDATION QUERIES — Chạy sau khi tạo schema để kiểm tra
-- =============================================================================

-- Kiểm tra tất cả bảng đã được tạo:
-- SELECT table_name FROM information_schema.tables
-- WHERE table_schema = 'public' ORDER BY table_name;

-- Kiểm tra tất cả indexes:
-- SELECT indexname, tablename FROM pg_indexes
-- WHERE schemaname = 'public' ORDER BY tablename, indexname;

-- Kiểm tra tất cả foreign keys:
-- SELECT conname, conrelid::regclass AS table, confrelid::regclass AS ref_table
-- FROM pg_constraint WHERE contype = 'f' ORDER BY conrelid::regclass::text;

-- Kiểm tra seed data:
-- SELECT * FROM companies;
-- SELECT name, start_time, end_time, is_default FROM shifts ORDER BY name;
-- SELECT name FROM departments ORDER BY name;


-- =============================================================================
-- END OF SCHEMA
-- =============================================================================
-- Tables      : 20 (added visitor_logs 2026-07-18, added checkin_locations 2026-07-27, added leave_types/leave_allocations/leave_requests/holidays 2026-07-28, added integration_events/integration_clients 2026-08-05, xem docs/decisions.md)
-- Indexes     : 18 (gồm 3 PARTIAL indexes)
-- Triggers    : 12 (7 auto updated_at + 5 integration_events outbox, added 2026-08-05)
-- Constraints : 30+ (PK, FK, UNIQUE, CHECK)
-- Seed data   : companies, offices, shifts (4), departments (5), admin employee
-- =============================================================================

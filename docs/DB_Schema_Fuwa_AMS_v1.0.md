**DATABASE SCHEMA**

**FUWA ATTENDANCE MANAGEMENT SYSTEM**

| **Sản phẩm:**           | Fuwa Attendance Management System                                               |
| ----------------------- | ------------------------------------------------------------------------------- |
| **Phiên bản:**          | v1.0                                                                            |
| **Ngày tạo:**           | 07/2026                                                                         |
| **Tác giả:**            | Nguyễn Phan Anh Minh - PM & Dev Lead                                            |
| **Database:**           | PostgreSQL 16                                                                   |
| **ORM:**                | SQLAlchemy 2.0 + Alembic migrations                                             |
| **Tài liệu liên quan:** | PRD v1.0 \| System Architecture Document v1.0 \| Hardware Integration Spec v1.0 |

Đà Nẵng, tháng 7 năm 2026

# **1\. NGUYÊN TẮC THIẾT KẾ DATABASE**

| **Nguyên tắc**              | **Áp dụng**                                                                                                                            |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| **UUID primary key**        | Tất cả bảng dùng UUID v4, gen_random_uuid(). Ngoại lệ: device_commands dùng SERIAL INTEGER vì ADMS protocol yêu cầu CommandID dạng số. |
| **Soft delete**             | Không xóa dữ liệu thật. Dùng is_active=false cho employees, shifts, devices. Giữ toàn bộ lịch sử chấm công.                            |
| **Audit trail**             | Mọi thay đổi thủ công trên attendance_records ghi vào audit_logs. Device events lưu raw_payload nguyên vẹn.                            |
| **TIMESTAMPTZ**             | Tất cả timestamp dùng TIMESTAMPTZ (với timezone), lưu UTC, hiển thị theo UTC+7. Tránh bug khi server không ở Việt Nam.                 |
| **created_at / updated_at** | Mọi bảng đều có 2 cột này. updated_at tự động update qua SQLAlchemy onupdate=func.now().                                               |
| **Normalize hợp lý**        | 3NF cho data chính. Không over-normalize - JSONB cho raw_payload thay vì tách bảng phức tạp.                                           |
| **Index strategy**          | Index theo pattern query thực tế. Không index mọi cột. Partial index cho processed=false để query nhanh.                               |

# **2\. SƠ ĐỒ QUAN HỆ (ERD)**

┌──────────────────────────────────────────────────────────────────────┐

│ COMPANY CONTEXT │

│ │

│ ┌─────────────┐ ┌──────────────┐ ┌──────────────────────┐ │

│ │ companies │────│ departments │ │ offices │ │

│ │ (1 record) │ │ (phòng ban) │ │ (cơ sở + GPS) │ │

│ └──────┬──────┘ └──────┬───────┘ └─────────┬────────────┘ │

│ │ 1:N │ 1:N │ 1:N │

│ └───────────────────┼──────────────────────┘ │

│ │ │

│ ▼ │

│ ┌──────────────┐ ┌──────────────┐ │

│ │ employees │ │ shifts │ │

│ │(user + roles)│◄───────│ (ca làm) │ │

│ └──────┬───────┘ └──────┬───────┘ │

└──────────────────────────────────────────────────────────────────────┘

│ 1:N │ 1:N

┌──────────────────────────┼───────────────────────┘

│ │

▼ ▼

┌─────────────────┐ ┌───────────────────────────────────────────────┐

│ devices │ │ attendance_records │

│ (ZKTeco thiết │ │ (employee_id,shift_id,date) UNIQUE │

│ bị chấm công) │ │ status: on_time/late/absent/incomplete │

└────────┬────────┘ │ type: onsite/remote/manual │

│ 1:N └───────────────────────────────────────────────┘

▼ ▲

┌────────────────────┐ process │

│ device_events │─────────────┘

│ (raw ATTLOG data) │

└────────────────────┘

│ 1:N

▼

┌────────────────────┐ ┌──────────────┐ ┌──────────────────────────┐

│ device_commands │ │kiosk_tokens │ │ audit_logs │

│ (command queue) │ │(guard screen)│ │ (thay đổi manual CC) │

└────────────────────┘ └──────────────┘ └──────────────────────────┘

## **2.1. Catalog các bảng**

| **Bảng**           | **Nhóm**       | **Số cột ước tính** | **Mô tả ngắn**                        |
| ------------------ | -------------- | ------------------- | ------------------------------------- |
| companies          | Cấu hình       | 10                  | Thông tin công ty, logo, GPS mặc định |
| offices            | Cấu hình       | 10                  | Cơ sở vật lý, tọa độ GPS riêng        |
| departments        | Cấu hình       | 7                   | Phòng ban, manager                    |
| shifts             | Cấu hình       | 10                  | Ca làm, giờ vào/ra, tolerance         |
| employees          | Nhân sự & Auth | 18                  | Nhân viên + tài khoản đăng nhập       |
| devices            | Hardware       | 12                  | Thiết bị ZKTeco, token ADMS           |
| device_events      | Hardware       | 10                  | Raw event từ ZKTeco (ATTLOG)          |
| device_commands    | Hardware       | 9                   | Command queue server→device           |
| attendance_records | Chấm công      | 15                  | Bản ghi chấm công đã xử lý (FINAL)    |
| kiosk_tokens       | Auth           | 8                   | Token màn hình bảo vệ                 |
| visitor_logs       | Auth           | 8                   | Khách vãng lai đăng ký tại kiosk (thêm 2026-07-18) |
| refresh_tokens     | Auth           | 7                   | JWT refresh tokens                    |
| audit_logs         | Audit          | 10                  | Lịch sử thay đổi thủ công             |

# **3\. NHÓM BẢNG CẤU HÌNH**

## **3.1. Bảng: companies**

Lưu thông tin công ty khách hàng. Mỗi installation = 1 bản ghi companies duy nhất.

| **Cột**           | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                                    |
| ----------------- | ---------------- | ---------------------------------- | -------------------------------------------- |
| **id**            | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() | Primary key                                  |
| name              | VARCHAR(255)     | NOT NULL                           | Tên công ty hiển thị trên UI                 |
| address           | TEXT             |                                    | Địa chỉ công ty                              |
| logo_url          | TEXT             |                                    | URL logo (upload → lưu path local)           |
| timezone          | VARCHAR(50)      | DEFAULT 'Asia/Ho_Chi_Minh'         | Múi giờ - dùng cho hiển thị timestamp        |
| gps_radius_m      | INTEGER          | DEFAULT 100                        | Bán kính GPS mặc định (mét) cho tất cả cơ sở |
| default_days      | INTEGER\[\]      | DEFAULT '{1,2,3,4,5}'              | Ngày làm việc mặc định 1=T2...7=CN           |
| default_start     | TIME             | DEFAULT '08:30'                    | Giờ vào mặc định                             |
| default_end       | TIME             | DEFAULT '17:30'                    | Giờ ra mặc định                              |
| default_tolerance | INTEGER          | DEFAULT 10                         | Phút cho phép trễ mặc định                   |
| created_at        | TIMESTAMPTZ      | DEFAULT NOW()                      |                                              |
| updated_at        | TIMESTAMPTZ      | DEFAULT NOW()                      |                                              |

## **3.2. Bảng: offices**

Các cơ sở vật lý của công ty. Mỗi cơ sở có tọa độ GPS riêng để validate remote check-in.

| **Cột**           | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                               |
| ----------------- | ---------------- | ---------------------------------- | --------------------------------------- |
| **id**            | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() |                                         |
| name              | VARCHAR(255)     | NOT NULL                           | Tên cơ sở: Trụ sở HN, VP HCM...         |
| address           | TEXT             |                                    | Địa chỉ đầy đủ                          |
| latitude          | DECIMAL(10,8)    |                                    | Vĩ độ (ví dụ: 16.06778)                 |
| longitude         | DECIMAL(11,8)    |                                    | Kinh độ (ví dụ: 108.22083)              |
| gps_radius_meters | INTEGER          | DEFAULT 100                        | Override GPS radius riêng cho cơ sở này |
| is_active         | BOOLEAN          | DEFAULT true                       |                                         |
| created_at        | TIMESTAMPTZ      | DEFAULT NOW()                      |                                         |
| updated_at        | TIMESTAMPTZ      | DEFAULT NOW()                      |                                         |

## **3.3. Bảng: departments**

Phòng ban của công ty. Mỗi nhân viên thuộc 1 phòng ban.

| **Cột**    | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                                 |
| ---------- | ---------------- | ---------------------------------- | ----------------------------------------- |
| **id**     | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() |                                           |
| name       | VARCHAR(255)     | NOT NULL                           | Tên phòng ban: Sale, IT, HR...            |
| manager_id | UUID             | FK→employees                       | Trưởng phòng - nullable, SET NULL khi xóa |
| is_active  | BOOLEAN          | DEFAULT true                       |                                           |
| created_at | TIMESTAMPTZ      | DEFAULT NOW()                      |                                           |
| updated_at | TIMESTAMPTZ      | DEFAULT NOW()                      |                                           |

Circular reference: departments.manager_id → employees, employees.department_id → departments. Xử lý bằng cách tạo departments trước với manager_id=NULL, sau đó thêm employees rồi update manager_id.

## **3.4. Bảng: shifts (Ca làm)**

Ca làm việc. Mỗi ca có giờ vào/ra và phút tolerance. Nhân viên được gán 1 ca mặc định.

| **Cột**           | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                                             |
| ----------------- | ---------------- | ---------------------------------- | ----------------------------------------------------- |
| **id**            | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() |                                                       |
| name              | VARCHAR(100)     | NOT NULL                           | Ca hành chính, Ca sáng, Ca tối...                     |
| start_time        | TIME             | NOT NULL                           | Giờ bắt đầu ca (VD: 08:30)                            |
| end_time          | TIME             | NOT NULL                           | Giờ kết thúc ca (VD: 17:30)                           |
| tolerance_minutes | INTEGER          | DEFAULT 10                         | Phút cho phép trễ - deadline = start_time + tolerance |
| working_days      | INTEGER\[\]      | DEFAULT '{1,2,3,4,5}'              | Array ngày: 1=T2...5=T6...7=CN                        |
| is_overnight      | BOOLEAN          | DEFAULT false                      | Ca tối qua đêm (VD: 20:00-08:00 hôm sau)              |
| is_default        | BOOLEAN          | DEFAULT false                      | Ca mặc định gán cho nhân viên mới                     |
| is_active         | BOOLEAN          | DEFAULT true                       |                                                       |
| created_at        | TIMESTAMPTZ      | DEFAULT NOW()                      |                                                       |
| updated_at        | TIMESTAMPTZ      | DEFAULT NOW()                      |                                                       |

CONSTRAINT: Chỉ có 1 bản ghi is_default=true tại 1 thời điểm. Enforce bằng partial unique index: CREATE UNIQUE INDEX ON shifts(is_default) WHERE is_default=true;

# **4\. NHÓM NHÂN SỰ & AUTHENTICATION**

## **4.1. Bảng: employees**

Bảng trung tâm - vừa là hồ sơ nhân viên, vừa là tài khoản đăng nhập. Mỗi nhân viên = 1 bản ghi.

| **Cột**        | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                                          |
| -------------- | ---------------- | ---------------------------------- | -------------------------------------------------- |
| **id**         | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() |                                                    |
| department_id  | UUID             | FK→departments                     | Nullable - Director không gắn phòng ban            |
| office_id      | UUID             | FK→offices                         | Cơ sở làm việc chính                               |
| shift_id       | UUID             | FK→shifts                          | Ca làm mặc định                                    |
| full_name      | VARCHAR(255)     | NOT NULL                           | Họ tên đầy đủ                                      |
| email          | VARCHAR(255)     | UNIQUE \| NOT NULL                 | Email đăng nhập - UNIQUE                           |
| password_hash  | VARCHAR(255)     | NOT NULL                           | bcrypt hash, cost=12. Không lưu plain text         |
| role           | VARCHAR(20)      | NOT NULL                           | DIRECTOR \| HR \| EMPLOYEE \| GUARD                |
| job_title      | VARCHAR(255)     |                                    | Chức danh: Giám đốc, Trưởng nhóm...                |
| employee_code  | VARCHAR(50)      | UNIQUE                             | Mã nhân viên nội bộ (NV001, NV002...)              |
| device_user_id | VARCHAR(50)      | UNIQUE                             | ID nhân viên trên thiết bị ZKTeco - map với ATTLOG |
| phone          | VARCHAR(20)      |                                    | Số điện thoại                                      |
| allow_remote   | BOOLEAN          | DEFAULT false                      | Cho phép chấm công GPS hay không                   |
| photo_url      | TEXT             |                                    | URL ảnh đại diện                                   |
| is_active      | BOOLEAN          | DEFAULT true                       | Soft delete                                        |
| last_login_at  | TIMESTAMPTZ      |                                    | Lần đăng nhập cuối                                 |
| created_at     | TIMESTAMPTZ      | DEFAULT NOW()                      |                                                    |
| updated_at     | TIMESTAMPTZ      | DEFAULT NOW()                      |                                                    |

### **CHECK constraint cho role**

ALTER TABLE employees ADD CONSTRAINT chk_role

CHECK (role IN ('DIRECTOR', 'HR', 'EMPLOYEE', 'GUARD'));

\-- Device user ID chỉ cần cho EMPLOYEE/GUARD, không bắt buộc cho DIRECTOR/HR

\-- Enforce ở application layer, không phải DB constraint

## **4.2. Bảng: refresh_tokens**

JWT refresh token store. Access token (15 phút) không cần lưu DB. Refresh token lưu để có thể revoke.

| **Cột**     | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                                   |
| ----------- | ---------------- | ---------------------------------- | ------------------------------------------- |
| **id**      | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() |                                             |
| employee_id | UUID             | FK→employees \| NOT NULL           |                                             |
| token_hash  | VARCHAR(255)     | UNIQUE \| NOT NULL                 | SHA-256 hash của token thật (không lưu raw) |
| expires_at  | TIMESTAMPTZ      | NOT NULL                           | Hết hạn sau 7 ngày                          |
| is_revoked  | BOOLEAN          | DEFAULT false                      | Revoke khi logout hoặc detect anomaly       |
| created_at  | TIMESTAMPTZ      | DEFAULT NOW()                      |                                             |
| revoked_at  | TIMESTAMPTZ      |                                    | Thời điểm revoke                            |

## **4.3. Bảng: kiosk_tokens**

Token đặc biệt cho màn hình bảo vệ tại cổng. Không expire, không phải JWT. IT admin tạo 1 lần.

| **Cột**      | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                               |
| ------------ | ---------------- | ---------------------------------- | --------------------------------------- |
| **id**       | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() |                                         |
| token        | VARCHAR(64)      | UNIQUE \| NOT NULL                 | UUID v4 raw - lưu trong cookie HttpOnly |
| device_id    | UUID             | FK→devices                         | Thiết bị kiosk này phục vụ              |
| office_id    | UUID             | FK→offices                         | Cơ sở kiosk này monitor                 |
| created_by   | UUID             | FK→employees \| NOT NULL           | Admin tạo token                         |
| last_used_at | TIMESTAMPTZ      |                                    | Lần cuối sử dụng - để detect idle       |
| is_active    | BOOLEAN          | DEFAULT true                       | Revoke khi cần thay token               |
| created_at   | TIMESTAMPTZ      | DEFAULT NOW()                      |                                         |

## **4.4. Bảng: visitor_logs** (thêm 2026-07-18, xem docs/decisions.md gap #2)

Log khách vãng lai đăng ký thủ công tại kiosk (KIOSK-04). KHÔNG tạo attendance_record - dùng riêng cho người không phải nhân viên. Trường hợp nhân viên quên thẻ/vân tay lỗi dùng luồng khác: bảo vệ chọn nhân viên có sẵn trên kiosk UI, hệ thống tạo attendance_records type='manual' trực tiếp (không qua bảng này).

| **Cột**        | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                                                    |
| -------------- | ---------------- | ----------------------------------- | ------------------------------------------------------------- |
| **id**         | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() |                                                                |
| kiosk_token_id | UUID             | FK→kiosk_tokens                     | Kiosk nào ghi nhận (GUARD không có JWT nên không có user_id)  |
| device_id      | UUID             | FK→devices                          | Thiết bị/kiosk tại cổng nào                                    |
| office_id      | UUID             | FK→offices                          | Cơ sở nào                                                      |
| visitor_name   | VARCHAR(255)     | NOT NULL                            | Tên khách                                                      |
| id_number      | VARCHAR(50)      |                                     | CCCD/CMND, nhập tay                                            |
| vehicle_plate  | VARCHAR(20)      |                                     | Biển số xe                                                     |
| purpose        | TEXT             |                                     | Mục đích đến (giao hàng, họp...)                               |
| created_at     | TIMESTAMPTZ      | DEFAULT NOW()                       |                                                                |

# **5\. NHÓM BẢNG HARDWARE**

## **5.1. Bảng: devices**

Thiết bị ZKTeco được quản lý. Mỗi thiết bị có token riêng để xác thực ADMS push event.

| **Cột**           | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                                             |
| ----------------- | ---------------- | ---------------------------------- | ----------------------------------------------------- |
| **id**            | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() |                                                       |
| office_id         | UUID             | FK→offices                         | Thiết bị đặt tại cơ sở nào                            |
| name              | VARCHAR(100)     | NOT NULL                           | ZKT-CongChinh, ZKT-CongPhu...                         |
| serial_number     | VARCHAR(50)      | UNIQUE \| NOT NULL                 | Serial number trên thiết bị vật lý                    |
| device_token      | VARCHAR(64)      | UNIQUE \| NOT NULL                 | Token xác thực ADMS - server tạo khi thêm thiết bị    |
| ip_address        | INET             |                                    | IP trong LAN. Nullable nếu device không có IP cố định |
| port              | INTEGER          | DEFAULT 4370                       | Port ZKTeco SDK (mặc định 4370)                       |
| firmware_version  | VARCHAR(50)      |                                    | Phiên bản firmware, cập nhật khi device handshake     |
| last_attlog_stamp | INTEGER          | DEFAULT 0                          | Timestamp mốc đồng bộ ATTLOG - tránh re-sync          |
| last_online_at    | TIMESTAMPTZ      |                                    | Lần cuối nhận heartbeat. NULL = chưa kết nối          |
| is_active         | BOOLEAN          | DEFAULT true                       |                                                       |
| created_at        | TIMESTAMPTZ      | DEFAULT NOW()                      |                                                       |
| updated_at        | TIMESTAMPTZ      | DEFAULT NOW()                      |                                                       |

## **5.2. Bảng: device_events**

Raw event từ thiết bị ZKTeco - lưu nguyên vẹn để audit và re-process nếu cần. KHÔNG BAO GIỜ xóa (archive sau 90 ngày).

| **Cột**        | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                                     |
| -------------- | ---------------- | ---------------------------------- | --------------------------------------------- |
| **id**         | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() |                                               |
| device_id      | UUID             | FK→devices \| NOT NULL             |                                               |
| device_user_id | VARCHAR(50)      | NOT NULL                           | User ID từ ATTLOG - chưa map sang employee    |
| event_type     | VARCHAR(30)      | NOT NULL                           | checkin \| checkout \| access_denied          |
| event_time     | TIMESTAMPTZ      | NOT NULL                           | Timestamp theo đồng hồ thiết bị (cần đồng bộ) |
| verify_mode    | VARCHAR(20)      |                                    | face \| fingerprint \| card \| password       |
| raw_payload    | JSONB            | NOT NULL                           | Toàn bộ data từ ATTLOG dòng đó                |
| processed      | BOOLEAN          | DEFAULT false                      | RQ worker đã xử lý chưa                       |
| processed_at   | TIMESTAMPTZ      |                                    | Thời điểm worker xử lý thành công             |
| error          | TEXT             |                                    | Error message nếu xử lý thất bại              |
| created_at     | TIMESTAMPTZ      | DEFAULT NOW()                      |                                               |

BUSINESS RULE: Nếu event_type='checkin' với device_user_id không map được với employee nào → đặt error, processed=true, KHÔNG tạo attendance_record. Log để HR review.

## **5.3. Bảng: device_commands**

Command queue server → device. Device nhận command qua heartbeat getrequest.

PRIMARY KEY là SERIAL INTEGER (không phải UUID) vì ADMS protocol yêu cầu CommandID phải là số nguyên - device dùng để track kết quả.

| **Cột**      | **Kiểu dữ liệu** | **Ràng buộc**          | **Mô tả**                                     |
| ------------ | ---------------- | ---------------------- | --------------------------------------------- |
| **id**       | SERIAL           | 🔑 PK                  | Auto-increment INTEGER - CommandID trong ADMS |
| device_id    | UUID             | FK→devices \| NOT NULL |                                               |
| command_text | TEXT             | NOT NULL               | VD: DATE TIME:2026-07-17 08:30:00             |
| status       | VARCHAR(20)      | DEFAULT 'pending'      | pending → sent → done \| error                |
| result_code  | INTEGER          |                        | 0=thành công, khác 0=lỗi (từ device)          |
| result_text  | TEXT             |                        | Mô tả kết quả từ device                       |
| created_at   | TIMESTAMPTZ      | DEFAULT NOW()          |                                               |
| sent_at      | TIMESTAMPTZ      |                        | Thời điểm gửi cho device (trả qua heartbeat)  |
| completed_at | TIMESTAMPTZ      |                        | Thời điểm device confirm xong                 |

\-- CHECK constraint cho status

ALTER TABLE device_commands ADD CONSTRAINT chk_cmd_status

CHECK (status IN ('pending', 'sent', 'done', 'error'));

# **6\. BẢNG CHẤM CÔNG - ATTENDANCE RECORDS**

## **6.1. Bảng: attendance_records**

Bảng quan trọng nhất. Kết quả chấm công đã xử lý, là nguồn dữ liệu cho báo cáo và dashboard.

| **Cột**           | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                                                    |
| ----------------- | ---------------- | ---------------------------------- | ------------------------------------------------------------ |
| **id**            | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() |                                                              |
| employee_id       | UUID             | FK→employees \| NOT NULL           |                                                              |
| shift_id          | UUID             | FK→shifts \| NOT NULL              | Ca làm áp dụng ngày đó (snapshot, không thay đổi khi sửa ca) |
| date              | DATE             | NOT NULL                           | Ngày làm việc                                                |
| check_in_time     | TIMESTAMPTZ      |                                    | Giờ vào - NULL nếu chưa check-in                             |
| check_out_time    | TIMESTAMPTZ      |                                    | Giờ ra - NULL nếu chưa check-out                             |
| status            | VARCHAR(20)      | NOT NULL \| DEFAULT 'absent'       | on_time \| late \| absent \| incomplete                      |
| type              | VARCHAR(20)      | NOT NULL                           | onsite \| remote \| manual                                   |
| check_in_lat      | DECIMAL(10,8)    |                                    | Vĩ độ khi remote check-in                                    |
| check_in_lng      | DECIMAL(11,8)    |                                    | Kinh độ khi remote check-in                                  |
| check_in_accuracy | DECIMAL(8,2)     |                                    | Độ chính xác GPS (mét)                                       |
| source_event_id   | UUID             | FK→device_events                   | Event gốc nếu từ thiết bị                                    |
| note              | TEXT             |                                    | Ghi chú nếu HR thêm thủ công                                 |
| created_by        | UUID             | FK→employees                       | NULL=từ thiết bị \| có giá trị=HR nhập tay                   |
| created_at        | TIMESTAMPTZ      | DEFAULT NOW()                      |                                                              |
| updated_at        | TIMESTAMPTZ      | DEFAULT NOW()                      |                                                              |

\-- UNIQUE constraint - 1 NV chỉ có 1 bản ghi chấm công / ca / ngày

ALTER TABLE attendance_records ADD CONSTRAINT uq_attendance_per_shift_day

UNIQUE (employee_id, shift_id, date);

\-- CHECK constraint cho status

ALTER TABLE attendance_records ADD CONSTRAINT chk_att_status

CHECK (status IN ('on_time', 'late', 'absent', 'incomplete'));

\-- CHECK constraint cho type

ALTER TABLE attendance_records ADD CONSTRAINT chk_att_type

CHECK (type IN ('onsite', 'remote', 'manual'));

# **7\. BẢNG AUDIT LOG**

## **7.1. Bảng: audit_logs**

Ghi lại mọi thay đổi thủ công trên attendance_records. Thiết bị ghi tự động không cần audit log (device_events đã là source of truth).

| **Cột**    | **Kiểu dữ liệu** | **Ràng buộc**                      | **Mô tả**                                    |
| ---------- | ---------------- | ---------------------------------- | -------------------------------------------- |
| **id**     | UUID             | 🔑 PK \| DEFAULT gen_random_uuid() |                                              |
| table_name | VARCHAR(100)     | NOT NULL                           | Tên bảng bị thay đổi                         |
| record_id  | UUID             | NOT NULL                           | ID của bản ghi bị thay đổi                   |
| action     | VARCHAR(10)      | NOT NULL                           | INSERT \| UPDATE \| DELETE                   |
| old_values | JSONB            |                                    | Giá trị trước khi thay đổi (NULL nếu INSERT) |
| new_values | JSONB            |                                    | Giá trị sau khi thay đổi (NULL nếu DELETE)   |
| changed_by | UUID             | FK→employees                       | Nhân viên thực hiện thay đổi                 |
| changed_at | TIMESTAMPTZ      | DEFAULT NOW()                      |                                              |
| ip_address | INET             |                                    | IP của người dùng                            |
| user_agent | TEXT             |                                    | Browser/client info                          |

\-- CHECK constraint cho action

ALTER TABLE audit_logs ADD CONSTRAINT chk_audit_action

CHECK (action IN ('INSERT', 'UPDATE', 'DELETE'));

\-- Không bao giờ UPDATE hoặc DELETE audit_logs

\-- Enforce qua permission: app user không có UPDATE/DELETE privilege trên bảng này

\-- REVOKE UPDATE, DELETE ON audit_logs FROM fuwa_app_user;

# **8\. INDEXES**

Chỉ tạo index theo actual query pattern. Không index mọi cột foreign key.

## **8.1. Indexes quan trọng**

| **Tên index**          | **Columns**                               | **Loại** | **Tối ưu cho query**               |
| ---------------------- | ----------------------------------------- | -------- | ---------------------------------- |
| **ATTENDANCE RECORDS** |                                           |          |                                    |
| idx_att_emp_date       | (employee_id, date)                       | BTREE    | Xem lịch cá nhân, calendar view    |
| idx_att_date           | (date)                                    | BTREE    | Dashboard hôm nay, báo cáo tháng   |
| idx_att_status_date    | (status, date)                            | BTREE    | Filter theo trạng thái             |
| **DEVICE EVENTS**      |                                           |          |                                    |
| idx_devevt_unprocessed | (processed) WHERE processed=false         | PARTIAL  | RQ worker query job cần xử lý      |
| idx_devevt_device_time | (device_id, event_time DESC)              | BTREE    | Event log trên device detail page  |
| idx_devevt_user        | (device_user_id)                          | BTREE    | Map user_id → employee khi process |
| **EMPLOYEES**          |                                           |          |                                    |
| idx_emp_email          | (email)                                   | UNIQUE   | Login lookup                       |
| idx_emp_device_user_id | (device_user_id)                          | UNIQUE   | Map ATTLOG → employee              |
| idx_emp_active_dept    | (is_active, department_id)                | BTREE    | Filter nhân viên theo phòng ban    |
| **DEVICE COMMANDS**    |                                           |          |                                    |
| idx_devcmd_pending     | (device_id,status) WHERE status='pending' | PARTIAL  | Heartbeat query command cho device |
| **AUDIT LOGS**         |                                           |          |                                    |
| idx_audit_table_record | (table_name, record_id)                   | BTREE    | Xem lịch sử thay đổi 1 record      |
| idx_audit_changed_at   | (changed_at DESC)                         | BTREE    | Audit log gần nhất                 |

## **8.2. DDL tạo indexes**

\-- attendance_records

CREATE INDEX idx_att_emp_date ON attendance_records(employee_id, date);

CREATE INDEX idx_att_date ON attendance_records(date);

CREATE INDEX idx_att_status_date ON attendance_records(status, date);

\-- device_events (PARTIAL index - quan trọng)

CREATE INDEX idx_devevt_unprocessed ON device_events(id)

WHERE processed = false;

CREATE INDEX idx_devevt_device_time ON device_events(device_id, event_time DESC);

CREATE INDEX idx_devevt_user ON device_events(device_user_id);

\-- employees

\-- (email, device_user_id đã có UNIQUE index tự động)

CREATE INDEX idx_emp_active_dept ON employees(is_active, department_id);

\-- device_commands (PARTIAL index - quan trọng)

CREATE INDEX idx_devcmd_pending ON device_commands(device_id)

WHERE status = 'pending';

\-- audit_logs

CREATE INDEX idx_audit_table_record ON audit_logs(table_name, record_id);

CREATE INDEX idx_audit_changed_at ON audit_logs(changed_at DESC);

\-- shifts: partial unique index cho is_default

CREATE UNIQUE INDEX idx_shifts_single_default ON shifts(is_default)

WHERE is_default = true;

# **9\. MIGRATION STRATEGY (ALEMBIC)**

## **9.1. Thứ tự tạo bảng**

Alembic migration phải chạy theo đúng thứ tự sau để tránh foreign key violation:

| **Bước** | **Bảng**                            | **Lý do thứ tự**                           |
| -------- | ----------------------------------- | ------------------------------------------ |
| **1**    | companies                           | Không phụ thuộc bảng nào                   |
| **2**    | offices, shifts                     | Chỉ phụ thuộc companies                    |
| **3**    | departments (manager_id=NULL)       | Tạo trước, chưa có manager                 |
| **4**    | employees                           | Phụ thuộc departments, offices, shifts     |
| **5**    | ALTER departments ADD FK manager_id | Thêm FK manager sau khi employees đã có    |
| **6**    | devices                             | Phụ thuộc offices                          |
| **7**    | device_events, device_commands      | Phụ thuộc devices                          |
| **8**    | attendance_records                  | Phụ thuộc employees, shifts, device_events |
| **9**    | kiosk_tokens, refresh_tokens        | Phụ thuộc employees, devices               |
| **10**   | visitor_logs                        | Phụ thuộc kiosk_tokens, devices, offices (thêm 2026-07-18) |
| **11**   | audit_logs                          | Phụ thuộc employees - tạo cuối             |
| **12**   | CREATE INDEX (tất cả)               | Sau khi tất cả bảng và constraint đã tạo   |

## **9.2. Seed data ban đầu**

\-- 1. Tạo company (1 bản ghi duy nhất)

INSERT INTO companies (name, timezone) VALUES ('Công ty XYZ', 'Asia/Ho_Chi_Minh');

\-- 2. Tạo office mặc định

INSERT INTO offices (name, address) VALUES ('Trụ sở chính', '...');

\-- 3. Tạo ca hành chính mặc định

INSERT INTO shifts (name, start_time, end_time, tolerance_minutes, is_default)

VALUES ('Ca hành chính', '08:30', '17:30', 10, true);

\-- 4. Tạo tài khoản DIRECTOR đầu tiên

INSERT INTO employees (full_name, email, password_hash, role)

VALUES ('Admin', '<admin@company.com>', bcrypt_hash('changeme'), 'DIRECTOR');

\-- ⚠ Bắt buộc đổi password sau lần đăng nhập đầu tiên

# **10\. FULL DDL - CREATE TABLE STATEMENTS**

\-- Enable UUID extension

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

\-- ─── companies ───────────────────────────────────────────────────────

CREATE TABLE companies (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

name VARCHAR(255) NOT NULL,

address TEXT,

logo_url TEXT,

timezone VARCHAR(50) DEFAULT 'Asia/Ho_Chi_Minh',

gps_radius_meters INTEGER DEFAULT 100,

default_work_days INTEGER\[\] DEFAULT '{1,2,3,4,5}',

default_start_time TIME DEFAULT '08:30',

default_end_time TIME DEFAULT '17:30',

default_tolerance_min INTEGER DEFAULT 10,

created_at TIMESTAMPTZ DEFAULT NOW(),

updated_at TIMESTAMPTZ DEFAULT NOW()

);

\-- ─── offices ──────────────────────────────────────────────────────────

CREATE TABLE offices (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

name VARCHAR(255) NOT NULL,

address TEXT,

latitude DECIMAL(10,8),

longitude DECIMAL(11,8),

gps_radius_meters INTEGER DEFAULT 100,

is_active BOOLEAN DEFAULT true,

created_at TIMESTAMPTZ DEFAULT NOW(),

updated_at TIMESTAMPTZ DEFAULT NOW()

);

\-- ─── shifts ───────────────────────────────────────────────────────────

CREATE TABLE shifts (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

name VARCHAR(100) NOT NULL,

start_time TIME NOT NULL,

end_time TIME NOT NULL,

tolerance_minutes INTEGER DEFAULT 10,

working_days INTEGER\[\] DEFAULT '{1,2,3,4,5}',

is_overnight BOOLEAN DEFAULT false,

is_default BOOLEAN DEFAULT false,

is_active BOOLEAN DEFAULT true,

created_at TIMESTAMPTZ DEFAULT NOW(),

updated_at TIMESTAMPTZ DEFAULT NOW()

);

CREATE UNIQUE INDEX idx_shifts_single_default ON shifts(is_default)

WHERE is_default = true;

\-- ─── departments ──────────────────────────────────────────────────────

CREATE TABLE departments (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

name VARCHAR(255) NOT NULL,

manager_id UUID, -- FK added after employees

is_active BOOLEAN DEFAULT true,

created_at TIMESTAMPTZ DEFAULT NOW(),

updated_at TIMESTAMPTZ DEFAULT NOW()

);

\-- ─── employees ────────────────────────────────────────────────────────

CREATE TABLE employees (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

department_id UUID REFERENCES departments(id) ON DELETE SET NULL,

office_id UUID REFERENCES offices(id),

shift_id UUID REFERENCES shifts(id),

full_name VARCHAR(255) NOT NULL,

email VARCHAR(255) UNIQUE NOT NULL,

password_hash VARCHAR(255) NOT NULL,

role VARCHAR(20) NOT NULL

CHECK (role IN ('DIRECTOR','HR','EMPLOYEE','GUARD')),

job_title VARCHAR(255),

employee_code VARCHAR(50) UNIQUE,

device_user_id VARCHAR(50) UNIQUE,

phone VARCHAR(20),

allow_remote BOOLEAN DEFAULT false,

photo_url TEXT,

is_active BOOLEAN DEFAULT true,

last_login_at TIMESTAMPTZ,

created_at TIMESTAMPTZ DEFAULT NOW(),

updated_at TIMESTAMPTZ DEFAULT NOW()

);

\-- Add manager FK after employees exists

ALTER TABLE departments ADD CONSTRAINT fk_dept_manager

FOREIGN KEY (manager_id) REFERENCES employees(id) ON DELETE SET NULL;

\-- ─── devices ──────────────────────────────────────────────────────────

CREATE TABLE devices (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

office_id UUID REFERENCES offices(id),

name VARCHAR(100) NOT NULL,

serial_number VARCHAR(50) UNIQUE NOT NULL,

device_token VARCHAR(64) UNIQUE NOT NULL,

ip_address INET,

port INTEGER DEFAULT 4370,

firmware_version VARCHAR(50),

last_attlog_stamp INTEGER DEFAULT 0,

last_online_at TIMESTAMPTZ,

is_active BOOLEAN DEFAULT true,

created_at TIMESTAMPTZ DEFAULT NOW(),

updated_at TIMESTAMPTZ DEFAULT NOW()

);

\-- ─── device_events ────────────────────────────────────────────────────

CREATE TABLE device_events (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

device_id UUID NOT NULL REFERENCES devices(id),

device_user_id VARCHAR(50) NOT NULL,

event_type VARCHAR(30) NOT NULL,

event_time TIMESTAMPTZ NOT NULL,

verify_mode VARCHAR(20),

raw_payload JSONB NOT NULL,

processed BOOLEAN DEFAULT false,

processed_at TIMESTAMPTZ,

error TEXT,

created_at TIMESTAMPTZ DEFAULT NOW()

);

\-- ─── device_commands ──────────────────────────────────────────────────

CREATE TABLE device_commands (

id SERIAL PRIMARY KEY, -- INTEGER for ADMS CommandID

device_id UUID NOT NULL REFERENCES devices(id),

command_text TEXT NOT NULL,

status VARCHAR(20) DEFAULT 'pending'

CHECK (status IN ('pending','sent','done','error')),

result_code INTEGER,

result_text TEXT,

created_at TIMESTAMPTZ DEFAULT NOW(),

sent_at TIMESTAMPTZ,

completed_at TIMESTAMPTZ

);

\-- ─── attendance_records ───────────────────────────────────────────────

CREATE TABLE attendance_records (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

employee_id UUID NOT NULL REFERENCES employees(id),

shift_id UUID NOT NULL REFERENCES shifts(id),

date DATE NOT NULL,

check_in_time TIMESTAMPTZ,

check_out_time TIMESTAMPTZ,

status VARCHAR(20) NOT NULL DEFAULT 'absent'

CHECK (status IN ('on_time','late','absent','incomplete')),

type VARCHAR(20) NOT NULL

CHECK (type IN ('onsite','remote','manual')),

check_in_lat DECIMAL(10,8),

check_in_lng DECIMAL(11,8),

check_in_accuracy DECIMAL(8,2),

source_event_id UUID REFERENCES device_events(id),

note TEXT,

created_by UUID REFERENCES employees(id),

created_at TIMESTAMPTZ DEFAULT NOW(),

updated_at TIMESTAMPTZ DEFAULT NOW(),

UNIQUE (employee_id, shift_id, date)

);

\-- ─── kiosk_tokens ────────────────────────────────────────────────────

CREATE TABLE kiosk_tokens (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

token VARCHAR(64) UNIQUE NOT NULL,

device_id UUID REFERENCES devices(id),

office_id UUID REFERENCES offices(id),

created_by UUID NOT NULL REFERENCES employees(id),

last_used_at TIMESTAMPTZ,

is_active BOOLEAN DEFAULT true,

created_at TIMESTAMPTZ DEFAULT NOW()

);

\-- ─── visitor_logs (added 2026-07-18) ─────────────────────────────────

CREATE TABLE visitor_logs (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

kiosk_token_id UUID REFERENCES kiosk_tokens(id),

device_id UUID REFERENCES devices(id),

office_id UUID REFERENCES offices(id),

visitor_name VARCHAR(255) NOT NULL,

id_number VARCHAR(50),

vehicle_plate VARCHAR(20),

purpose TEXT,

created_at TIMESTAMPTZ DEFAULT NOW()

);

\-- ─── refresh_tokens ───────────────────────────────────────────────────

CREATE TABLE refresh_tokens (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

employee_id UUID NOT NULL REFERENCES employees(id),

token_hash VARCHAR(255) UNIQUE NOT NULL,

expires_at TIMESTAMPTZ NOT NULL,

is_revoked BOOLEAN DEFAULT false,

created_at TIMESTAMPTZ DEFAULT NOW(),

revoked_at TIMESTAMPTZ

);

\-- ─── audit_logs ───────────────────────────────────────────────────────

CREATE TABLE audit_logs (

id UUID PRIMARY KEY DEFAULT gen_random_uuid(),

table_name VARCHAR(100) NOT NULL,

record_id UUID NOT NULL,

action VARCHAR(10) NOT NULL CHECK (action IN ('INSERT','UPDATE','DELETE')),

old_values JSONB,

new_values JSONB,

changed_by UUID REFERENCES employees(id),

changed_at TIMESTAMPTZ DEFAULT NOW(),

ip_address INET,

user_agent TEXT

);
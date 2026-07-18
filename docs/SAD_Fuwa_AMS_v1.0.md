**SYSTEM ARCHITECTURE DOCUMENT**

**HỆ THỐNG QUẢN LÝ CHẤM CÔNG FUWA AMS**

| **Sản phẩm:**           | Fuwa Attendance Management System                          |
| ----------------------- | ---------------------------------------------------------- |
| **Phiên bản:**          | v1.0                                                       |
| **Ngày tạo:**           | 07/2026                                                    |
| **Tác giả:**            | Nguyễn Phan Anh Minh - PM & Dev Lead                       |
| **Dự án:**              | Megatech Technology Solutions - Phần mềm tích hợp thiết bị |
| **Tài liệu liên quan:** | PRD Fuwa AMS v1.0                                          |

Đà Nẵng, tháng 7 năm 2026

# **1\. TỔNG QUAN KIẾN TRÚC**

## **1.1. Nguyên tắc thiết kế**

| **Nguyên tắc**              | **Áp dụng cụ thể**                                                                                                                                   |
| --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| **On-premise first**        | Mỗi khách hàng triển khai trên server riêng, dữ liệu độc lập hoàn toàn. Không có shared cloud database.                                              |
| **Boring stack**            | FastAPI + PostgreSQL + Redis + React. Không dùng framework mới chưa được kiểm chứng. Ưu tiên ổn định, dễ debug, dễ tìm developer.                    |
| **Single codebase**         | Một repo duy nhất cho tất cả khách hàng. Khác nhau chỉ ở file .env và feature flags. Tuyệt đối không fork code.                                      |
| **Hardware-agnostic layer** | Backend xử lý event từ hardware qua adapter interface. Phase 1 chỉ có ZKTeco adapter, nhưng có thể thêm Hikvision/Dahua sau không cần refactor core. |
| **API-first**               | Toàn bộ business logic nằm trong FastAPI. React chỉ gọi API, không xử lý business logic. Mobile app Phase 2 dùng cùng API.                           |
| **Async processing**        | ZKTeco push event → FastAPI nhận ngay và trả 200 OK → RQ Worker xử lý async. Tránh timeout nếu xử lý chậm.                                           |

## **1.2. Kiến trúc tổng thể (High-Level)**

╔══════════════════════════════════════════════════════════════╗

║ CLIENT LAYER ║

║ ┌─────────────────┐ ┌────────────┐ ┌───────────────┐ ║

║ │ React Web App │ │ Kiosk │ │ Mobile (P2) │ ║

║ │ (HR / Director) │ │ Screen │ │ React Native │ ║

║ └────────┬────────┘ └─────┬──────┘ └───────┬───────┘ ║

╚═══════════╪════════════════════╪═══════════════════╪═════════╝

│ HTTPS │ HTTPS │ HTTPS

╔═══════════╪════════════════════╪═══════════════════╪═════════╗

║ ┌────────▼────────────────────▼───────────────────▼──────┐ ║

║ │ Nginx (Reverse Proxy) │ ║

║ │ Port 80/443 - SSL Termination │ ║

║ └──────────────────────────┬─────────────────────────────┘ ║

║ APPLICATION LAYER ║

║ ┌───────────────────────────▼─────────────────────────────┐ ║

║ │ FastAPI Backend (Port 8000) │ ║

║ │ auth/ │ employees/ │ attendance/ │ devices/ │ reports/ │ ║

║ └───────────────────────────┬─────────────────────────────┘ ║

║ ┌─────────────────────┼──────────────────┐ ║

║ ▼ ▼ ▼ ║

║ ┌──────────────┐ ┌──────────────────┐ ┌─────────────┐ ║

║ │ PostgreSQL │ │ Redis │ │ RQ Worker │ ║

║ │ Port 5432 │ │ Port 6379 │ │ (Background)│ ║

║ │ Primary DB │ │ Cache + Queue │ │ Event proc. │ ║

║ └──────────────┘ └──────────────────┘ └─────────────┘ ║

╚══════════════════════════════════════════════════════════════╝

HARDWARE LAYER

╔══════════════════════════════════════════════════════════════╗

║ ┌─────────────────────┐ ┌───────────────────────────┐ ║

║ │ ZKTeco SenseFace4A │ │ ZKTeco SenseFace4A #2 │ ║

║ │ (Push SDK / ADMS) │ │ (Cổng phụ, kho...) │ ║

║ └──────────┬──────────┘ └──────────────┬────────────┘ ║

║ └─────────────────────────────────────────────┐ ║

║ POST /api/webhook/zkteco │ ║

╚══════════════════════════════════════════════════════════╝

# **2\. CÁC THÀNH PHẦN HỆ THỐNG**

## **2.1. Frontend - React Web App**

| **Thuộc tính**       | **Chi tiết**                                                        |
| -------------------- | ------------------------------------------------------------------- |
| **Framework**        | React 18 + Vite + Tailwind CSS                                      |
| **State management** | Zustand (lightweight, đủ cho scope này - không dùng Redux)          |
| **HTTP client**      | Axios với interceptor tự động attach JWT header                     |
| **Router**           | React Router v6 - protected routes theo role                        |
| **Charts**           | Recharts - bar chart phòng ban trên Dashboard                       |
| **Build output**     | Static files, được serve bởi Nginx                                  |
| **Kiosk screen**     | Route /kiosk riêng, polling 5 giây, token cookie 1 năm              |
| **Responsive**       | Desktop (1280px+) và Tablet (768px+). Mobile không yêu cầu Phase 1. |

## **2.2. Backend API - FastAPI**

| **Thuộc tính**      | **Chi tiết**                                                             |
| ------------------- | ------------------------------------------------------------------------ |
| **Framework**       | FastAPI 0.110+ (Python 3.11+), Uvicorn ASGI server                       |
| **Authentication**  | JWT (access token 15 phút) + Refresh token (7 ngày, lưu HttpOnly cookie) |
| **Kiosk auth**      | Token riêng lưu cookie 1 năm, scope giới hạn đọc kiosk-only              |
| **ORM**             | SQLAlchemy 2.0 (async) + Alembic migrations                              |
| **Validation**      | Pydantic v2 cho request/response schemas                                 |
| **Background jobs** | RQ (Redis Queue) - xử lý device events async                             |
| **API docs**        | Auto Swagger UI tại /docs (disable trên production)                      |
| **CORS**            | Allow chỉ từ domain nội bộ (cấu hình qua ALLOWED_ORIGINS env)            |
| **Rate limiting**   | slowapi - 100 req/phút/IP, webhook endpoint riêng không limit            |
| **Health check**    | GET /health - trả về status từng service (DB, Redis, worker)             |

## **2.3. Database - PostgreSQL 16**

| **Thuộc tính**       | **Chi tiết**                                                                      |
| -------------------- | --------------------------------------------------------------------------------- |
| **Engine**           | PostgreSQL 16 - chạy trong Docker container                                       |
| **Connection pool**  | asyncpg pool, max 20 connections                                                  |
| **Migrations**       | Alembic - versioned migrations, rollback được                                     |
| **Backup**           | pg_dump chạy tự động 02:00 hàng ngày qua RQ Scheduler, giữ 30 bản                 |
| **Storage ước tính** | ~50MB/năm với 100 nhân viên + 2 thiết bị (device_events được archive sau 90 ngày) |
| **Index quan trọng** | attendance_records(employee_id, date), device_events(device_id, created_at)       |

## **2.4. Cache & Queue - Redis + RQ**

| **Mục đích**        | **Chi tiết**                                                           |
| ------------------- | ---------------------------------------------------------------------- |
| **Job Queue**       | RQ Queue 'default' - xử lý device events từ ZKTeco                     |
| **Scheduler**       | RQ Scheduler - pg_dump backup 02:00 hàng ngày, clean old device_events, `finalize_daily_attendance` 23:59 hàng ngày (thêm 2026-07-18, xem decisions.md) |
| **Cache**           | Cache dashboard summary 30 giây (TTL), tránh query DB mỗi lần refresh  |
| **Token blacklist** | Lưu JWT đã logout, TTL = thời gian còn lại của token                   |
| **Session**         | Không dùng Redis cho session - dùng stateless JWT                      |
| **Persistence**     | Redis AOF enabled - không mất job queue khi restart                    |

## **2.5. Hardware - ZKTeco SenseFace 4A**

| **Thuộc tính**     | **Chi tiết**                                                                     |
| ------------------ | -------------------------------------------------------------------------------- |
| **Giao tiếp**      | Push SDK (ADMS) - thiết bị chủ động gửi event khi có check-in                    |
| **Protocol**       | HTTP POST đến server URL, không cần polling từ server                            |
| **Authentication** | Device token trong header X-Device-Token (cấu hình khi thêm thiết bị)            |
| **Event types**    | checkin / checkout / access_denied / device_online / device_offline              |
| **Payload**        | JSON: {device_id, user_id, timestamp, event_type, verify_mode}                   |
| **Offline mode**   | Thiết bị lưu event local khi mất mạng, tự sync khi có kết nối lại                |
| **User sync**      | Server push danh sách nhân viên + enrollment data xuống thiết bị khi có thay đổi |
| **Network req.**   | Thiết bị và server phải cùng LAN hoặc thiết bị có thể reach server IP:port       |

## **2.6. Nginx - Reverse Proxy**

| **Route**           | **Destination**                                          |
| ------------------- | -------------------------------------------------------- |
| **/**               | → Static files React build (index.html + assets)         |
| **/api/\***         | → FastAPI backend :8000                                  |
| **/kiosk**          | → Static files (React route, same build)                 |
| **/api/webhook/\*** | → FastAPI :8000, không rate limit, whitelist IP thiết bị |
| **SSL**             | Let's Encrypt hoặc self-signed cert cho LAN              |
| **Gzip**            | Bật gzip cho static assets, giảm bandwidth               |

# **3\. DATABASE SCHEMA**

Tất cả bảng đều có: id (UUID), created_at, updated_at. Soft delete qua is_active flag thay vì DELETE.

## **3.1. Sơ đồ quan hệ (ERD Overview)**

companies ─────────────┐

│ │

│ 1:N │ 1:N

▼ ▼

departments offices ◄──── devices

│ │ │

│ 1:N │ │ 1:N

▼ ▼ ▼

employees ◄──────── shifts device_events

│ (raw log)

│ │ process

│ 1:N ▼

└──────────► attendance_records ◄─┘

(processed, final)

**Bổ sung 2026-07-18 (xem decisions.md):** bảng `visitor_logs` (kiosk_token_id → kiosk_tokens, device_id → devices, office_id → offices) lưu khách vãng lai đăng ký tại kiosk — độc lập với attendance_records, không có cột updated_at (bảng insert-only).

## **3.2. Chi tiết các bảng**

### **Bảng: employees**

| **Cột**        | **Kiểu dữ liệu** | **Ràng buộc**        | **Mô tả**                        |
| -------------- | ---------------- | -------------------- | -------------------------------- |
| id             | UUID             | PK, default gen_uuid | Primary key                      |
| full_name      | VARCHAR(255)     | NOT NULL             | Họ tên đầy đủ                    |
| email          | VARCHAR(255)     | UNIQUE, NOT NULL     | Email đăng nhập                  |
| password_hash  | VARCHAR(255)     | NOT NULL             | bcrypt hash                      |
| role           | VARCHAR(20)      | NOT NULL             | DIRECTOR/HR/EMPLOYEE/GUARD       |
| department_id  | UUID             | FK departments       | Nullable - Director không gắn PB |
| office_id      | UUID             | FK offices           | Cơ sở chính làm việc             |
| shift_id       | UUID             | FK shifts            | Ca làm mặc định                  |
| device_user_id | VARCHAR(50)      | UNIQUE               | ID trên thiết bị ZKTeco          |
| allow_remote   | BOOLEAN          | DEFAULT false        | Cho phép chấm công GPS           |
| photo_url      | TEXT             |                      | URL ảnh đại diện                 |
| is_active      | BOOLEAN          | DEFAULT true         | Soft delete                      |

### **Bảng: shifts (Ca làm)**

| **Cột**           | **Kiểu dữ liệu** | **Ràng buộc** | **Mô tả**                         |
| ----------------- | ---------------- | ------------- | --------------------------------- |
| id                | UUID             | PK            |                                   |
| name              | VARCHAR(100)     | NOT NULL      | Tên ca: Ca hành chính, Ca sáng... |
| start_time        | TIME             | NOT NULL      | Giờ vào ca                        |
| end_time          | TIME             | NOT NULL      | Giờ ra ca                         |
| tolerance_minutes | INTEGER          | DEFAULT 10    | Phút cho phép trễ                 |
| working_days      | INTEGER\[\]      |               | Array ngày \[1,2,3,4,5\] = T2-T6  |
| is_default        | BOOLEAN          | DEFAULT false | Ca mặc định cho NV mới            |
| is_active         | BOOLEAN          | DEFAULT true  | Ngừng hoạt động (không xóa)       |

### **Bảng: devices (Thiết bị ZKTeco)**

| **Cột**        | **Kiểu dữ liệu** | **Ràng buộc** | **Mô tả**                   |
| -------------- | ---------------- | ------------- | --------------------------- |
| id             | UUID             | PK            |                             |
| name           | VARCHAR(100)     | NOT NULL      | Tên thiết bị: ZKT-CongChinh |
| ip_address     | INET             | NOT NULL      | IP của thiết bị trong LAN   |
| port           | INTEGER          | DEFAULT 4370  | Port ZKTeco SDK             |
| serial_number  | VARCHAR(50)      | UNIQUE        | Serial number thiết bị      |
| device_token   | VARCHAR(64)      | UNIQUE        | Token xác thực push event   |
| office_id      | UUID             | FK offices    | Thiết bị đặt tại cơ sở nào  |
| last_online_at | TIMESTAMPTZ      |               | Lần cuối nhận được event    |
| is_active      | BOOLEAN          | DEFAULT true  |                             |

### **Bảng: device_events (Raw event từ thiết bị)**

| **Cột**        | **Kiểu dữ liệu** | **Ràng buộc** | **Mô tả**                          |
| -------------- | ---------------- | ------------- | ---------------------------------- |
| id             | UUID             | PK            |                                    |
| device_id      | UUID             | FK devices    | Thiết bị gửi event                 |
| device_user_id | VARCHAR(50)      | NOT NULL      | User ID trên thiết bị              |
| event_type     | VARCHAR(30)      | NOT NULL      | checkin/checkout/access_denied     |
| event_time     | TIMESTAMPTZ      | NOT NULL      | Thời gian theo thiết bị            |
| raw_payload    | JSONB            | NOT NULL      | Toàn bộ JSON từ thiết bị, để debug |
| processed      | BOOLEAN          | DEFAULT false | RQ worker đã xử lý chưa            |
| processed_at   | TIMESTAMPTZ      |               | Thời điểm worker xử lý             |

### **Bảng: attendance_records (Kết quả chấm công đã xử lý)**

| **Cột**         | **Kiểu dữ liệu** | **Ràng buộc**    | **Mô tả**                                        |
| --------------- | ---------------- | ---------------- | ------------------------------------------------ |
| id              | UUID             | PK               |                                                  |
| employee_id     | UUID             | FK employees     | Nhân viên                                        |
| shift_id        | UUID             | FK shifts        | Ca làm áp dụng ngày đó                           |
| date            | DATE             | NOT NULL         | Ngày làm việc                                    |
| check_in_time   | TIMESTAMPTZ      |                  | Giờ vào (null = chưa check-in)                   |
| check_out_time  | TIMESTAMPTZ      |                  | Giờ ra (null = chưa check-out)                   |
| status          | VARCHAR(20)      | NOT NULL         | on_time/late/absent/incomplete                   |
| type            | VARCHAR(20)      | NOT NULL         | onsite/remote/manual                             |
| check_in_lat    | DECIMAL(10,8)    |                  | Tọa độ nếu remote                                |
| check_in_lng    | DECIMAL(11,8)    |                  | Tọa độ nếu remote                                |
| source_event_id | UUID             | FK device_events | Event gốc nếu từ thiết bị                        |
| note            | TEXT             |                  | Ghi chú nếu chấm tay thủ công                    |
| created_by      | UUID             | FK employees     | Null nếu từ thiết bị, có giá trị nếu HR nhập tay |

UNIQUE constraint: (employee_id, shift_id, date) - 1 nhân viên chỉ có 1 bản ghi chấm công mỗi ca mỗi ngày.

# **4\. LUỒNG DỮ LIỆU (DATA FLOW)**

## **4.1. Luồng chấm công Onsite - ZKTeco Push**

\[Nhân viên\] → quét mặt/vân tay tại ZKTeco SenseFace 4A

↓ ZKTeco nhận dạng cục bộ trong firmware (không cần server)

\[ZKTeco Firmware\] → POST /api/webhook/zkteco

Header: X-Device-Token: &lt;device_token&gt;

Body: {device_id, user_id, event_type: 'checkin', timestamp, verify_mode}

↓ Nginx forward → FastAPI

\[FastAPI /api/webhook/zkteco\]

1\. Validate device_token → tìm device trong DB

2\. Insert device_events (processed=false)

3\. Enqueue job vào RQ Queue

4\. Return HTTP 200 OK ngay lập tức (< 50ms)

↓ Async - RQ Worker nhận job

\[RQ Worker - process_device_event()\]

1\. Lấy device_event từ DB

2\. Map device_user_id → employee_id

3\. Tính status: so sánh event_time với shift.start_time + tolerance

4\. Upsert attendance_records (check_in hoặc check_out)

5\. Update device_events.processed = true

6\. Invalidate Redis cache dashboard

↓ 5 giây sau

\[Kiosk Screen\] → GET /api/kiosk/recent-events

→ Hiển thị kết quả check-in mới nhất

## **4.2. Luồng chấm công Remote - GPS**

\[Nhân viên\] → mở browser trên điện thoại

→ Đăng nhập → Chấm công remote

↓ Browser yêu cầu quyền GPS

\[Frontend React\]

navigator.geolocation.getCurrentPosition()

→ Nhận {latitude, longitude, accuracy}

→ POST /api/attendance/remote-checkin

Body: {lat, lng, timestamp}

↓ Gọi API

\[FastAPI /api/attendance/remote-checkin\]

1\. Validate JWT token - lấy employee_id

2\. Kiểm tra allow_remote = true

3\. Lấy office GPS của cơ sở nhân viên

4\. Tính khoảng cách Haversine formula

distance = haversine(emp_lat, emp_lng, office_lat, office_lng)

5\. Nếu distance > office.gps_radius → reject 403

6\. Nếu OK → insert attendance_records (type=remote)

7\. Return 200 OK với attendance record

↓

\[Frontend\] → Hiển thị kết quả: Đúng giờ / Muộn / Từ chối

## **4.3. Luồng xem Báo cáo tháng**

\[HR\] → Chọn kỳ báo cáo → GET /api/reports/monthly?month=06&year=2026

↓ FastAPI xử lý

\[FastAPI\]

1\. Kiểm tra Redis cache (key: report:2026-06)

→ Cache hit: return ngay

→ Cache miss: query DB

2\. Query attendance_records JOIN employees JOIN shifts

GROUP BY employee_id

COUNT status IN (on_time, late, absent, incomplete)

3\. Lưu kết quả vào Redis TTL=300s

4\. Return JSON array

↓ Frontend render + cho phép xuất

\[Frontend\] → Render table + nút Xuất Excel

→ Click Xuất: GET /api/reports/monthly/export

Server dùng openpyxl tạo .xlsx trả về file download

## **4.4. Luồng finalize trạng thái cuối ngày** (thêm 2026-07-18, xem decisions.md gap #11, #12)

RQ Scheduler job `finalize_daily_attendance` chạy 23:59 hàng ngày theo timezone công ty (Asia/Ho_Chi_Minh):

1\. Duyệt tất cả nhân viên is_active=true có ca làm áp dụng hôm đó (theo shifts.working_days)

2\. Với ca is_overnight=false: nếu chưa có attendance_record cho (employee_id, shift_id, date=hôm nay) → tạo record status=absent

3\. Với ca is_overnight=true (VD 20:00→08:00 hôm sau): SKIP xử lý ở lần chạy 23:59 của chính ngày check-in (ca chưa kết thúc thật) → xử lý bước 2 vào lần chạy 23:59 của NGÀY KẾ TIẾP

4\. Nếu record đã có check_in_time nhưng không có check_out_time → giữ nguyên status=incomplete (không tự tạo check_out)

5\. Invalidate Redis cache dashboard sau khi finalize xong

# **5\. THIẾT KẾ API**

## **5.1. Authentication Flow**

| **Endpoint**               | **Method** | **Mô tả**                                            |
| -------------------------- | ---------- | ---------------------------------------------------- |
| POST /api/auth/login       | **POST**   | Email+pass → JWT access token + refresh token cookie |
| POST /api/auth/refresh     | **POST**   | Dùng refresh token cookie → cấp access token mới     |
| POST /api/auth/logout      | **POST**   | Blacklist token, xóa refresh cookie                  |
| POST /api/auth/kiosk-token | **POST**   | DIRECTOR only - tạo kiosk token cho device           |
| PATCH /api/me/password     | **PATCH**  | Mọi role - tự đổi mật khẩu (thêm 2026-07-18)         |
| POST /api/employees/{id}/reset-password | **POST** | HR, DIR - reset mật khẩu tạm, trả trực tiếp trong response (thêm 2026-07-18) |

## **5.2. Core API Endpoints**

| **Endpoint**                   | **Method** | **Quyền & Mô tả**                                          |
| ------------------------------ | ---------- | ---------------------------------------------------------- |
| **DASHBOARD**                  |            |                                                            |
| /api/dashboard/summary         | **GET**    | DIRECTOR, HR - KPI cards hôm nay, cache 30s                |
| **ATTENDANCE**                 |            |                                                            |
| /api/attendance/daily          | **GET**    | HR, DIR đầy đủ; EMPLOYEE/GUARD chỉ xem của mình (mở 2026-07-18) |
| /api/attendance/calendar       | **GET**    | HR, DIR đầy đủ; EMPLOYEE/GUARD chỉ xem của mình (mở 2026-07-18) |
| /api/attendance/{id}           | **GET**    | HR, DIR đầy đủ; EMPLOYEE/GUARD chỉ record của mình - chi tiết CAL-05 (thêm 2026-07-18) |
| /api/attendance/remote-checkin | **POST**   | EMPLOYEE - chấm công GPS, dùng chung check-in/check-out theo lần gọi (sửa 2026-07-18), validate tọa độ server-side |
| /api/attendance/{id}           | **PATCH**  | HR, DIR - sửa giờ vào/ra thủ công, ghi audit log           |
| /api/attendance/manual         | **POST**   | HR, DIR - thêm bản ghi chấm tay                            |
| **EMPLOYEES**                  |            |                                                            |
| /api/employees                 | **GET**    | HR, DIR - danh sách, filter tên/PB/ca/role                 |
| /api/employees                 | **POST**   | HR, DIR - tạo nhân viên mới                                |
| /api/employees/{id}            | **PATCH**  | HR, DIR - cập nhật thông tin                               |
| /api/employees/{id}            | **DELETE** | DIR only - soft delete (is_active=false)                   |
| /api/employees/{id}/photo      | **POST**   | HR, DIR - upload ảnh đại diện, multipart, max 2MB (thêm 2026-07-18) |
| **DEVICES**                    |            |                                                            |
| /api/devices                   | **GET**    | DIR, HR - danh sách thiết bị + status online/offline       |
| /api/devices                   | **POST**   | DIR - thêm thiết bị, auto generate device_token            |
| /api/devices/{id}/ping         | **POST**   | DIR, HR - ping kiểm tra kết nối                            |
| /api/devices/{id}/sync-users   | **POST**   | DIR, HR - push danh sách NV + enrollment xuống thiết bị    |
| /api/devices/{id}/sync-time    | **POST**   | DIR, HR - đồng bộ đồng hồ thiết bị theo server             |
| /api/webhook/zkteco            | **POST**   | auth=device_token - nhận push event từ ZKTeco              |
| **REPORTS**                    |            |                                                            |
| /api/reports/monthly           | **GET**    | HR, DIR - tổng hợp theo kỳ (month/year hoặc start/end_date, mở 2026-07-18) |
| /api/reports/monthly/export    | **GET**    | HR, DIR - xuất .xlsx (dùng chung cho export ngày, mở 2026-07-18) |
| **SETTINGS**                   |            |                                                            |
| /api/settings/logo             | **POST**   | DIR only - upload logo công ty, multipart, max 2MB (thêm 2026-07-18) |
| **KIOSK**                      |            |                                                            |
| /api/kiosk/recent-events       | **GET**    | auth=kiosk_token - 20 check-in gần nhất, polling 5s        |
| /api/kiosk/visitor-log         | **POST**   | auth=kiosk_token - đăng ký khách vãng lai (đổi tên từ manual-entry, 2026-07-18) |
| /api/kiosk/manual-attendance   | **POST**   | auth=kiosk_token - NV quên thẻ, tạo attendance_record type=manual (thêm 2026-07-18) |

# **6\. KIẾN TRÚC TRIỂN KHAI (DEPLOYMENT)**

## **6.1. Cấu trúc Docker Compose**

docker-compose.yml

───────────────────────────────────────────────────────────────

services:

nginx: image: nginx:alpine

ports: \[80:80, 443:443\]

depends_on: \[backend, frontend\]

frontend: build: ./frontend

(React build, served by nginx)

backend: build: ./backend

image: fuwa-backend:latest

expose: \[8000\]

env_file: .env

depends_on: \[postgres, redis\]

worker: build: ./backend

command: rq worker default

env_file: .env

depends_on: \[redis, postgres\]

scheduler: build: ./backend

command: rqscheduler

depends_on: \[redis\]

postgres: image: postgres:16-alpine

volumes: \[pgdata:/var/lib/postgresql/data\]

expose: \[5432\]

redis: image: redis:7-alpine

command: redis-server --appendonly yes

expose: \[6379\]

volumes:

pgdata:

redis_data:

## **6.2. Cấu trúc thư mục dự án**

fuwa-ams/

├── backend/

│ ├── app/

│ │ ├── api/ # FastAPI routers

│ │ │ ├── auth.py

│ │ │ ├── attendance.py

│ │ │ ├── employees.py

│ │ │ ├── devices.py

│ │ │ ├── reports.py

│ │ │ └── webhook.py

│ │ ├── core/ # Config, security, dependencies

│ │ ├── models/ # SQLAlchemy models

│ │ ├── schemas/ # Pydantic schemas

│ │ ├── services/ # Business logic

│ │ │ ├── attendance_service.py

│ │ │ ├── gps_service.py

│ │ │ └── device_service.py

│ │ ├── jobs/ # RQ background jobs

│ │ │ ├── process_device_event.py

│ │ │ └── backup_database.py

│ │ └── adapters/ # Hardware adapters

│ │ └── zkteco.py # ZKTeco specific

│ ├── migrations/ # Alembic

│ ├── Dockerfile

│ └── requirements.txt

├── frontend/

│ ├── src/

│ │ ├── pages/ # Route-level components

│ │ ├── components/ # Reusable UI

│ │ ├── stores/ # Zustand stores

│ │ └── api/ # Axios API clients

│ └── Dockerfile

├── nginx/

│ └── nginx.conf

├── docker-compose.yml

├── docker-compose.prod.yml

└── .env.example

## **6.3. Environment Variables quan trọng**

| **Biến**                    | **Mô tả & Ví dụ**                                    |
| --------------------------- | ---------------------------------------------------- |
| DATABASE_URL                | postgresql+asyncpg://user:pass@postgres:5432/fuwa_db |
| REDIS_URL                   | redis://redis:6379/0                                 |
| SECRET_KEY                  | Random 64-char string cho JWT signing                |
| ACCESS_TOKEN_EXPIRE_MINUTES | 15 (phút)                                            |
| ALLOWED_ORIGINS             | <https://attendance.congtyabc.com> (CORS whitelist)  |
| GPS_DEFAULT_RADIUS_METERS   | 100 (bán kính GPS mặc định, override per office)     |
| ENABLE_GPS                  | true/false - feature flag chấm công GPS              |
| ENABLE_KIOSK                | true/false - feature flag màn hình kiosk             |
| COMPANY_NAME                | Công ty Cổ phần Fuwa                                 |
| SMTP_HOST / SMTP_PORT       | Cấu hình email cho reset password (tuỳ chọn)         |
| BACKUP_RETENTION_DAYS       | 30 - giữ backup bao nhiêu ngày                       |

## **6.4. Network & Port**

| **Service**       | **Port** | **Exposed**       | **Ghi chú**                           |
| ----------------- | -------- | ----------------- | ------------------------------------- |
| **Nginx**         | 80, 443  | **Public**        | Điểm vào duy nhất từ LAN/Internet     |
| **FastAPI**       | 8000     | Internal only     | Chỉ nginx forward vào                 |
| **PostgreSQL**    | 5432     | **Internal only** | Không expose ra ngoài                 |
| **Redis**         | 6379     | Internal only     | Không expose ra ngoài                 |
| **ZKTeco device** | → 443    | **Outbound**      | Device trong LAN push event ra server |

Firewall rule quan trọng: chỉ mở port 80/443 từ LAN. PostgreSQL và Redis không bao giờ mở ra ngoài. ZKTeco device phải có thể reach server qua HTTPS.

# **7\. BẢO MẬT (SECURITY)**

## **7.1. Authentication & Authorization**

- JWT access token: 15 phút, signed với HS256
- Refresh token: 7 ngày, lưu HttpOnly cookie (không accessible từ JavaScript)
- Token blacklist: lưu trong Redis với TTL = thời gian còn lại
- Kiosk token: UUID v4, không expire, scope=kiosk, lưu separate table
- Device token: UUID v4, per-device, gửi trong header X-Device-Token
- Mỗi API endpoint kiểm tra role trong JWT payload - không tin client
- **Role GUARD (thêm 2026-07-18, xem decisions.md gap #15):** nhân viên có role=GUARD KHÔNG bao giờ đăng nhập email/password vào admin UI qua JWT - họ vẫn chấm công bình thường qua thiết bị như mọi nhân viên khác (có attendance_record). Màn hình kiosk luôn xác thực bằng kiosk_token riêng do DIRECTOR cấp, hoàn toàn tách biệt khỏi tài khoản GUARD.

## **7.2. Data Protection**

- Password: bcrypt với cost factor 12
- HTTPS bắt buộc - HTTP redirect sang HTTPS
- Database: chạy trong Docker network riêng, không bind port ra host
- Sensitive fields: không log email/password trong application logs
- GPS coordinates: chỉ lưu khi nhân viên có allow_remote=true

## **7.3. Audit Trail**

- Mọi thao tác sửa/xóa attendance_records ghi vào bảng audit_logs: ai sửa, lúc nào, giá trị cũ/mới
- device_events.raw_payload giữ nguyên JSON gốc từ thiết bị - không bao giờ xóa (archive sau 90 ngày)
- Kiosk manual entry ghi rõ guard_id và timestamp

# **8\. HIỆU NĂNG & KHẢ NĂNG MỞ RỘNG**

## **8.1. Ước tính tải (Load Estimation)**

| **Metric**            | **Phase 1 (baseline)**       | **Phase 2 (growth)**          |
| --------------------- | ---------------------------- | ----------------------------- |
| Nhân viên             | ≤ 200                        | 500-1000                      |
| Thiết bị ZKTeco       | 1-5                          | 10-20                         |
| Push events/ngày      | ~400 (200 NV × 2)            | ~2000                         |
| Concurrent users      | ≤ 20                         | 50-100                        |
| DB size/năm           | ~50MB                        | ~200MB                        |
| Server spec tối thiểu | 4 vCPU / 8GB RAM / 100GB SSD | 8 vCPU / 16GB RAM / 200GB SSD |

## **8.2. Chiến lược cache**

| **Cache key**                   | **TTL & Chiến lược**                                                 |
| ------------------------------- | -------------------------------------------------------------------- |
| dashboard:summary:{date}        | TTL 30 giây - invalidate khi RQ worker tạo attendance record mới     |
| report:monthly:{year}-{month}   | TTL 300 giây - invalidate khi có bản ghi chấm công tháng đó thay đổi |
| kiosk:recent:{device_office_id} | TTL 10 giây - fresh đủ cho polling 5 giây                            |
| device:status:{device_id}       | TTL 60 giây - update mỗi khi nhận event từ device                    |

# **9\. BACKUP & KHÔI PHỤC**

## **9.1. Backup tự động**

| **Thành phần**  | **Chiến lược**                                                                                               |
| --------------- | ------------------------------------------------------------------------------------------------------------ |
| **PostgreSQL**  | pg_dump chạy lúc 02:00 hàng ngày qua RQ Scheduler. Nén gzip, lưu vào /backup/postgres/. Giữ 30 bản gần nhất. |
| **Redis**       | AOF persistence - Redis tự ghi mọi thao tác. Volume mount đảm bảo sống sót khi container restart.            |
| **File upload** | Ảnh nhân viên lưu trong volume được mount ra host. Backup cùng PostgreSQL dump.                              |
| **Source code** | Git repository. Deploy từ git pull không mất dữ liệu vì dữ liệu nằm trong volumes.                           |

## **9.2. Quy trình khôi phục**

- Lấy file backup mới nhất: ls -lt /backup/postgres/ | head -5
- Restore: gunzip -c backup_2026-07-01.sql.gz | psql -U postgres fuwa_db
- Restart services: docker compose restart backend worker
- Thời gian khôi phục ước tính: < 30 phút với DB size Phase 1

# **10\. HƯỚNG MỞ RỘNG TƯƠNG LAI (FUTURE ROADMAP)**

| **Phase**                       | **Nội dung kỹ thuật**                                                                                                                       |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| **Phase 2 - Mobile**            | React Native dùng cùng FastAPI endpoints. Thêm FCM push notifications. Remote check-in từ app thay vì browser.                              |
| **Phase 2 - Multi-device**      | Thêm adapter mới trong adapters/ cho Hikvision, Dahua. Core business logic không thay đổi. Chỉ cần viết adapter mới implement interface.    |
| **Phase 2 - Approval workflow** | Bảng leave_requests, approval_flows. Employee submit → HR approve. Tích hợp Zalo OA notification.                                           |
| **Phase 3 - Multi-tenant**      | Thêm companies table, tenant_id vào tất cả bảng. Row-level security PostgreSQL. API Gateway layer. Yêu cầu refactor lớn, không nên làm sớm. |
| **Phase 3 - Analytics**         | Read replica PostgreSQL cho reporting. Metabase hoặc custom BI dashboard. Export PDF báo cáo nâng cao.                                      |
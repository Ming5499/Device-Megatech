**IMPLEMENTATION SPEC**

**FUWA ATTENDANCE MANAGEMENT SYSTEM — PHASE 1**

| **Phiên bản:** | v1.0 |
| --- | --- |
| **Ngày tạo:** | 2026-07-18 |
| **Trạng thái:** | Sẵn sàng implementation |
| **Nguồn tổng hợp:** | PRD_Fuwa_AMS_v1.0.md, SAD_Fuwa_AMS_v1.0.md, API_Doc_Fuwa_AMS_v1.0.md, DB_Schema_Fuwa_AMS_v1.0.md, fuwa_ams_erd.sql, HIS_ZKTeco_Fuwa_AMS_v1.0.md, Deployment_SOP_Fuwa_AMS_v1.0.md, decisions.md |

Tài liệu này là **điểm vào duy nhất** cho việc code Phase 1. Nó không thay thế các tài liệu gốc — nó tổng hợp và làm rõ những gì cần build, trỏ tới tài liệu chi tiết khi cần, và nêu bật 15 quyết định bổ sung trong `decisions.md` (2026-07-18) mà các tài liệu gốc PRD/SAD ban đầu chưa có.

Không sửa tài liệu gốc khi code — gặp gap mới thì dừng lại, log vào `docs/decisions.md` theo đúng quy tắc CLAUDE.md, rồi mới tiếp tục.

---

# 1. PHẠM VI PHASE 1

Chi tiết đầy đủ: `PRD_Fuwa_AMS_v1.0.md` §3, §4, §7.

**Trong scope:** Web app (React) cho DIRECTOR/HR/EMPLOYEE, màn hình kiosk cho GUARD, tích hợp ZKTeco SenseFace 4A (ADMS/Push SDK), chấm công onsite + remote (GPS), quản lý nhân viên/ca/phòng ban/cơ sở, báo cáo tháng + xuất Excel, deploy Docker Compose on-premise.

**Ngoài scope Phase 1:** Mobile app, AI camera (ZKTeco tự xử lý), multi-tenant SaaS, payroll, workflow duyệt nghỉ phép, chatbot/Zalo OA, SSO/AD, thiết bị hãng khác, import Excel hàng loạt, dashboard chart nâng cao, OT report. **Bổ sung 2026-07-18:** KIOSK-03 (blacklist) cũng bị cắt khỏi Phase 1 — xem `decisions.md`.

**Ưu tiên:** P0 = bắt buộc go-live · P1 = ngay sau P0 · P2 = Phase 2. Danh sách đầy đủ theo module: PRD §4.1–§4.11.

---

# 2. KIẾN TRÚC & TECH STACK

Chi tiết đầy đủ: `SAD_Fuwa_AMS_v1.0.md` §1, §2, §6.

| Tầng | Công nghệ |
| --- | --- |
| Frontend | React 18 + Vite + Tailwind CSS, Zustand, React Router v6, Axios, Recharts |
| Backend | FastAPI (Python 3.11+) async, SQLAlchemy 2.0 + Alembic, Pydantic v2 |
| Database | PostgreSQL 16 |
| Cache/Queue | Redis + RQ (Redis Queue) + RQ Scheduler |
| Hardware | ZKTeco SenseFace 4A qua ADMS/Push SDK (server nhận, không poll device) |
| Deploy | Docker Compose, on-premise, 1 server/khách hàng |
| Reverse proxy | Nginx (SSL termination, route `/`, `/api/*`, `/iclock/*`) |

Nguyên tắc: on-premise first, boring stack, single codebase (khác biệt qua `.env` + feature flags), hardware-agnostic adapter layer, API-first, async event processing.

---

# 3. ACTORS & PHÂN QUYỀN

Chi tiết đầy đủ: `PRD_Fuwa_AMS_v1.0.md` §2, §6.3; `API_Doc_Fuwa_AMS_v1.0.md` §1.5.

| Role | Đăng nhập | Quyền chính |
| --- | --- | --- |
| **DIRECTOR** | Email/password (JWT) | Toàn quyền: cài đặt hệ thống, xóa nhân viên, quản lý thiết bị, xem mọi báo cáo |
| **HR** | Email/password (JWT) | Quản lý nhân sự, chấm công, thiết bị, báo cáo — không xóa nhân viên, không sửa cài đặt hệ thống |
| **EMPLOYEE** | Email/password (JWT) | Chấm công remote (nếu `allow_remote=true`), xem chấm công **của chính mình** |
| **GUARD** | **Không đăng nhập JWT** (quyết định 2026-07-18, gap #15) | Là nhân viên bình thường (có attendance_record qua thiết bị); tương tác hệ thống chỉ qua màn hình `/kiosk` bằng `kiosk_token` riêng, không qua tài khoản email/password |

**Thay đổi phân quyền 2026-07-18:** EMPLOYEE (và GUARD nếu có gọi API) được phép gọi `GET /api/attendance/daily`, `GET /api/attendance/calendar`, `GET /api/attendance/{id}` — hệ thống **tự động ép `emp_id` = chính người gọi**, bỏ qua `emp_id` khác được truyền vào; DIRECTOR/HR không bị giới hạn này. Chi tiết: `decisions.md` gap #1.

---

# 4. DATA MODEL

Nguồn thi hành (dùng để chạy migration): `fuwa_ams_erd.sql`. Mô tả song song dạng bảng: `DB_Schema_Fuwa_AMS_v1.0.md`.

## 4.1. Danh sách bảng (13 bảng)

| # | Bảng | Nhóm | Ghi chú |
| --- | --- | --- | --- |
| 1 | `companies` | Cấu hình | 1 record / installation |
| 2 | `offices` | Cấu hình | Cơ sở + GPS. 1 NV chỉ thuộc **đúng 1** office (`decisions.md` gap #9 — PRD 6.2 nói "nhiều cơ sở" là diễn đạt sai) |
| 3 | `shifts` | Cấu hình | `is_overnight` bật cho ca qua đêm; chỉ 1 `is_default=true` (partial unique index) |
| 4 | `departments` | Cấu hình | `manager_id` FK employees, thêm sau (circular ref) |
| 5 | `employees` | Nhân sự + Auth | Bảng trung tâm; role check CHECK constraint |
| 6 | `devices` | Hardware | ZKTeco, `device_token` cho ADMS auth |
| 7 | `device_events` | Hardware | Raw ATTLOG, không bao giờ xóa, archive sau 90 ngày |
| 8 | `device_commands` | Hardware | PK **SERIAL INTEGER** (không phải UUID) — ADMS yêu cầu CommandID số |
| 9 | `attendance_records` | Chấm công | Bảng quan trọng nhất. `UNIQUE(employee_id, shift_id, date)` |
| 10 | `kiosk_tokens` | Auth | Token kiosk, không expire |
| 11 | **`visitor_logs`** | Auth | **Mới 2026-07-18** — khách vãng lai tại kiosk, KHÔNG tạo attendance_record (`decisions.md` gap #2) |
| 12 | `refresh_tokens` | Auth | JWT refresh store |
| 13 | `audit_logs` | Audit | Immutable, chỉ INSERT (app user không có UPDATE/DELETE) |

## 4.2. Bảng mới: `visitor_logs`

```
id              UUID PK
kiosk_token_id  UUID FK -> kiosk_tokens (ai ghi nhận, vì GUARD không có JWT)
device_id       UUID FK -> devices
office_id       UUID FK -> offices
visitor_name    VARCHAR(255) NOT NULL
id_number       VARCHAR(50)
vehicle_plate   VARCHAR(20)
purpose         TEXT
created_at      TIMESTAMPTZ DEFAULT NOW()
```

Không có `updated_at` — bảng insert-only. NV quên thẻ **không** dùng bảng này — xem §6.5.

## 4.3. Cột đã có nhưng cần thêm xử lý ứng dụng

`employees.photo_url`, `companies.logo_url` đã tồn tại trong schema nhưng chưa có endpoint upload — xem §9.

---

# 5. BUSINESS RULES

Nguồn: `PRD_Fuwa_AMS_v1.0.md` §6; `HIS_ZKTeco_Fuwa_AMS_v1.0.md` §5; `decisions.md`.

## 5.1. Tính trạng thái chấm công

| Trạng thái | Điều kiện |
| --- | --- |
| `on_time` | `check_in_time ≤ shift.start_time + tolerance_minutes` |
| `late` | `check_in_time > shift.start_time + tolerance_minutes` |
| `absent` | Không có check-in, đã qua thời điểm finalize cuối ngày |
| `incomplete` | Có check-in, chưa có check-out tại thời điểm finalize |
| `manual` (type, không phải status) | HR/Director hoặc bảo vệ (qua kiosk) nhập tay |

## 5.2. Quy tắc chấm công

- 1 nhân viên = 1 bản ghi / ngày / ca (`UNIQUE(employee_id, shift_id, date)`)
- Check-in đầu tiên trong ngày = giờ vào; lần tiếp theo = giờ ra
- `device_events.device_user_id` → map sang `employees.device_user_id`; không map được → lưu `error`, không tạo attendance_record

## 5.3. Remote check-in/check-out (thay đổi 2026-07-18, `decisions.md` gap #10)

`POST /api/attendance/remote-checkin` xử lý **cả check-in và check-out** bằng cùng 1 endpoint, giống hệt logic xử lý ATTLOG từ thiết bị:

1. Lần gọi đầu tiên trong ngày (cùng ca) → tạo `check_in_time`, validate GPS
2. Lần gọi thứ 2 trong cùng ngày/ca → cập nhật `check_out_time`, validate GPS lại
3. Lần gọi thứ 3 trở lên → lỗi `ALREADY_CHECKED_OUT` (409)
4. Điều kiện: `employees.allow_remote = true`, khoảng cách Haversine đến `office` được gán ≤ `gps_radius_meters`

## 5.4. Finalize cuối ngày (mới 2026-07-18, `decisions.md` gap #11, #12)

RQ Scheduler job `finalize_daily_attendance` chạy **23:59 theo timezone công ty** (Asia/Ho_Chi_Minh):

1. Duyệt mọi nhân viên `is_active=true` có ca áp dụng hôm đó (`shifts.working_days`)
2. Ca **không** qua đêm (`is_overnight=false`): chưa có attendance_record → tạo `status=absent`
3. Ca **qua đêm** (`is_overnight=true`, VD 20:00→08:00): **SKIP** ở lần chạy 23:59 của chính ngày check-in (ca chưa kết thúc) → finalize thật vào lần chạy 23:59 của **ngày kế tiếp**
4. Có `check_in_time` nhưng không có `check_out_time` → giữ `status=incomplete`, không tự bịa `check_out_time`
5. Sau khi finalize: invalidate Redis cache `dashboard:summary:{date}`

`attendance_records.date` luôn = ngày nhân viên **check-in** (không phải ngày check-out của ca qua đêm).

## 5.5. Cảnh báo (mới 2026-07-18, `decisions.md` gap #13)

DASH-06 (vắng sau 30 phút vào ca) và DEV-08 (thiết bị offline > N phút): **chỉ hiển thị in-app** (banner đỏ trên Dashboard, badge đỏ trên menu Thiết bị) — **không gửi email**, không phụ thuộc cấu hình SMTP.

## 5.6. Reset mật khẩu (mới 2026-07-18, `decisions.md` gap #14)

`POST /api/employees/{id}/reset-password` luôn trả `temp_password` trực tiếp trong response JSON, **không phụ thuộc SMTP**. Nếu SMTP đã cấu hình (`SET-04`, optional), gửi thêm email như bước cộng thêm — HR vẫn có thể báo trực tiếp cho NV nếu SMTP chưa bật.

---

# 6. API SURFACE

Đặc tả đầy đủ (request/response mẫu, mã lỗi): `API_Doc_Fuwa_AMS_v1.0.md`. Danh sách dưới đây là checklist implementation — 🆕 = endpoint mới, ✏️ = hành vi thay đổi so với bản gốc, theo quyết định 2026-07-18.

## 6.1. Auth

| Method | Path | Ghi chú |
| --- | --- | --- |
| POST | `/api/auth/login` | |
| POST | `/api/auth/refresh` | |
| POST | `/api/auth/logout` | |
| POST | `/api/auth/kiosk-token` | DIRECTOR only |
| 🆕 PATCH | `/api/me/password` | Mọi role tự đổi mật khẩu |
| 🆕 POST | `/api/employees/{id}/reset-password` | Trả `temp_password` trực tiếp, `emailed: bool` |

## 6.2. Dashboard

| Method | Path | Ghi chú |
| --- | --- | --- |
| GET | `/api/dashboard/summary` | Cache 30s. Thêm banner alert vắng >30p (in-app only) |

## 6.3. Attendance

| Method | Path | Ghi chú |
| --- | --- | --- |
| ✏️ GET | `/api/attendance/daily` | EMPLOYEE/GUARD chỉ xem của mình |
| ✏️ GET | `/api/attendance/calendar` | EMPLOYEE/GUARD chỉ xem của mình; mỗi ô trả thêm `id` |
| 🆕 GET | `/api/attendance/{id}` | Chi tiết 1 record (CAL-05 popup) — EMPLOYEE/GUARD chỉ xem record của mình |
| ✏️ POST | `/api/attendance/remote-checkin` | Dùng chung check-in/check-out — xem §5.3 |
| PATCH | `/api/attendance/{id}` | HR/DIR sửa tay, ghi audit_logs |
| POST | `/api/attendance/manual` | HR/DIR thêm bản ghi tay |

## 6.4. Employees

| Method | Path | Ghi chú |
| --- | --- | --- |
| GET | `/api/employees` | |
| POST | `/api/employees` | |
| GET | `/api/employees/{id}` | |
| PATCH | `/api/employees/{id}` | |
| DELETE | `/api/employees/{id}` | Soft delete, DIRECTOR only |
| 🆕 POST | `/api/employees/{id}/photo` | multipart, max 2MB, jpg/png, resize ~400x400 |

## 6.5. Devices

Không đổi so với bản gốc. Xem `API_Doc_Fuwa_AMS_v1.0.md` §6.

## 6.6. Reports

| Method | Path | Ghi chú |
| --- | --- | --- |
| ✏️ GET | `/api/reports/monthly` | Nhận `month`+`year` HOẶC `start_date`+`end_date` (RPT-04) |
| ✏️ GET | `/api/reports/monthly/export` | Cùng logic kỳ; `start_date=end_date` = xuất 1 ngày (LOG-06), không cần endpoint riêng |

## 6.7. Settings

| Method | Path | Ghi chú |
| --- | --- | --- |
| GET | `/api/settings` | |
| PATCH | `/api/settings` | |
| 🆕 POST | `/api/settings/logo` | multipart, max 2MB, jpg/png, resize ~400x400, DIRECTOR only |

## 6.8. Kiosk

| Method | Path | Ghi chú |
| --- | --- | --- |
| GET | `/api/kiosk/recent-events` | Polling 5s |
| ✏️ POST | `/api/kiosk/visitor-log` | Đổi tên từ `manual-entry`. **Chỉ** khách vãng lai → `visitor_logs`, KHÔNG tạo attendance_record |
| 🆕 POST | `/api/kiosk/manual-attendance` | NV quên thẻ: chọn `employee_id` có sẵn + `action` (check_in/check_out) → tạo attendance_record `type=manual` qua kiosk_token |

## 6.9. ADMS Webhook (ZKTeco)

Không đổi. Chi tiết đầy đủ giao thức: `HIS_ZKTeco_Fuwa_AMS_v1.0.md`, `API_Doc_Fuwa_AMS_v1.0.md` §10.

| Method | Path |
| --- | --- |
| GET | `/iclock/cdata` (handshake) |
| POST | `/iclock/cdata` (ATTLOG push) |
| GET | `/iclock/getrequest` (heartbeat + command dispatch) |
| POST | `/iclock/devicecmd` (command result) |

---

# 7. BACKGROUND JOBS (RQ)

| Job | Trigger | Mô tả |
| --- | --- | --- |
| `process_device_event` | Enqueue ngay khi webhook `/iclock/cdata` POST nhận ATTLOG | Map `device_user_id`→employee, upsert `attendance_records`, tính `status` |
| 🆕 `finalize_daily_attendance` | RQ Scheduler, 23:59/ngày (Asia/Ho_Chi_Minh) | Xem §5.4 — đánh dấu `absent`, xử lý ca qua đêm |
| `backup_database` | RQ Scheduler, 02:00/ngày | `pg_dump` gzip, giữ `BACKUP_RETENTION_DAYS` (default 30) |
| Token cleanup | RQ Scheduler (định kỳ) | Xóa `refresh_tokens` đã hết hạn |

---

# 8. HARDWARE INTEGRATION (ZKTeco)

Không đổi so với `HIS_ZKTeco_Fuwa_AMS_v1.0.md` — implement đúng 4 endpoint ADMS ở §6.9, dùng code mẫu FastAPI trong tài liệu đó làm điểm khởi đầu. Lưu ý quan trọng khi code:

- Response của `/iclock/*` là **plain text**, không phải JSON
- Server không push command trực tiếp — command nằm trong `device_commands` (status `pending`→`sent`→`done`/`error`), trả cho device qua response của `getrequest` heartbeat tiếp theo
- `device_commands.id` là `SERIAL INTEGER`, không phải UUID (ADMS yêu cầu CommandID số)
- Test bắt buộc bằng thiết bị ZKTeco thật trước go-live — không có emulator (xem HIS §7 danh sách 14 test case)

---

# 9. FILE UPLOAD & STORAGE (mới 2026-07-18, `decisions.md` gap #4)

- Lưu vào Docker volume `/uploads` (đã có trong chiến lược backup của SAD §9.1)
- Giới hạn 2MB/file, chỉ nhận `jpg`/`png`
- Backend resize ảnh về ~400x400px trước khi lưu (dùng Pillow hoặc tương đương)
- 2 endpoint: `POST /api/employees/{id}/photo`, `POST /api/settings/logo` — xem §6.4, §6.7

---

# 10. SECURITY & NFR

Không đổi so với `PRD_Fuwa_AMS_v1.0.md` §5, `SAD_Fuwa_AMS_v1.0.md` §7, §8. Điểm cần lưu ý khi implement theo các quyết định mới:

- Kiểm tra quyền self-scope (EMPLOYEE/GUARD chỉ xem chấm công của mình) phải thực hiện ở **backend**, không tin filter phía client
- `visitor_logs` không chứa dữ liệu nhạy cảm về nhân viên nội bộ — nhưng vẫn nên giới hạn ai xem được (DIRECTOR/HR) nếu sau này thêm endpoint list
- File upload: validate MIME type thật (không chỉ dựa vào extension) để tránh upload file độc hại

---

# 11. MILESTONES (không đổi so với PRD §9)

| Milestone | Nội dung | Tuần |
| --- | --- | --- |
| M1 | Foundation: Auth + Employee + Shift CRUD | 1-2 |
| M2 | Hardware: ZKTeco integration + Device Mgmt | 3-4 |
| M3 | Core UI: Dashboard + Calendar + Log | 5-6 |
| M4 | Report + Kiosk + GPS remote | 7-8 |
| M5 | UAT + Fix bugs + Deploy SOP | 9-10 |

**Gợi ý vị trí các hạng mục mới trong milestone:**
- `finalize_daily_attendance` job → M1 (cùng lúc dựng attendance_records + shifts) hoặc M3 (khi Calendar cần dữ liệu đúng)
- `visitor_logs` + kiosk split endpoints → M4 (cùng lúc làm Kiosk)
- File upload (photo/logo) → M1/M3 (không phụ thuộc hardware)
- `/api/me/*` self-service → M3 (cùng Core UI, cần cho màn hình Profile EMPLOYEE nếu làm)

---

# 12. ACCEPTANCE CRITERIA

Danh sách P0 gốc: `PRD_Fuwa_AMS_v1.0.md` §8 (10 tiêu chí) + `HIS_ZKTeco...` §7 (14 test case) + `Deployment_SOP...` §5 (15 test case UAT).

**Bổ sung cần test thêm theo quyết định 2026-07-18:**

| # | Test case | Kết quả mong đợi |
| --- | --- | --- |
| 1 | EMPLOYEE gọi `/api/attendance/calendar?emp_id=<người khác>` | Server bỏ qua param, trả về lịch của chính EMPLOYEE đó |
| 2 | NV remote check-in rồi check-in lại lần 2 trong ngày | Lần 2 ghi nhận là check-out, không lỗi |
| 3 | NV remote gọi remote-checkin lần thứ 3 trong ngày | 409 `ALREADY_CHECKED_OUT` |
| 4 | NV không check-in cả ngày, ca hành chính (không overnight) | Sau 23:59, `status=absent` |
| 5 | NV check-in ca tối (overnight) lúc 20:00 | Job 23:59 cùng ngày SKIP; job 23:59 ngày hôm sau mới finalize |
| 6 | Bảo vệ đăng ký khách vãng lai qua kiosk | Ghi vào `visitor_logs`, KHÔNG có attendance_record mới |
| 7 | Bảo vệ chọn NV quên thẻ trên kiosk, bấm check-in | Tạo `attendance_records` `type=manual` |
| 8 | HR reset password khi SMTP chưa cấu hình | Response trả `temp_password`, `emailed:false`, không lỗi |
| 9 | Upload ảnh đại diện > 2MB | 400 `INVALID_FILE` |
| 10 | Xuất báo cáo với `start_date=end_date=<1 ngày>` | File Excel chỉ chứa dữ liệu ngày đó |

---

# 13. TÀI LIỆU THAM CHIẾU

| Tài liệu | Dùng khi nào |
| --- | --- |
| `PRD_Fuwa_AMS_v1.0.md` | Cần hiểu yêu cầu nghiệp vụ gốc, mức ưu tiên P0/P1/P2 |
| `SAD_Fuwa_AMS_v1.0.md` | Cần chi tiết kiến trúc, data flow, deployment, cache strategy |
| `API_Doc_Fuwa_AMS_v1.0.md` | Cần request/response mẫu, mã lỗi khi code từng endpoint |
| `DB_Schema_Fuwa_AMS_v1.0.md` + `fuwa_ams_erd.sql` | Cần DDL chính xác để chạy migration — **`fuwa_ams_erd.sql` là nguồn thi hành** |
| `HIS_ZKTeco_Fuwa_AMS_v1.0.md` | Cần code phần tích hợp ADMS/ZKTeco |
| `Deployment_SOP_Fuwa_AMS_v1.0.md` | Cần deploy/bàn giao cho khách hàng |
| `decisions.md` | Nguồn gốc của mọi thay đổi 🆕/✏️ trong spec này — tra khi cần hiểu "tại sao" |

---

# 14. GAP CÒN MỞ

Không có gap nào còn mở tính đến 2026-07-18 — toàn bộ 15 gap phát hiện trong quá trình brainstorm đã có quyết định trong `decisions.md` và được phản ánh vào tài liệu gốc. Gap phát sinh trong lúc code phải dừng lại và log vào `decisions.md` theo quy tắc CLAUDE.md, sau đó cập nhật spec này nếu ảnh hưởng đến implementation.

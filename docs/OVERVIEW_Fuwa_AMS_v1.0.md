**TÀI LIỆU TỔNG QUAN HỆ THỐNG**

**HỆ THỐNG QUẢN LÝ CHẤM CÔNG**

Fuwa Attendance Management System — Overview

| **Sản phẩm:**   | Fuwa Attendance Management System (Fuwa AMS)                              |
| --------------- | --------------------------------------------------------------------------- |
| **Phiên bản:**  | v1.0                                                                         |
| **Mục đích:**   | Tổng hợp toàn bộ tính năng đã triển khai + nghiệp vụ chi tiết, đối chiếu với code thực tế |
| **Nguồn:**      | `docs/PRD_Fuwa_AMS_v1.0.md`, `docs/fuwa_ams_erd.sql`, `docs/decisions.md`, và toàn bộ mã nguồn backend/frontend |
| **Ghi chú**     | Tài liệu này KHÔNG thay thế PRD gốc — chỉ bổ sung/đối chiếu thực trạng. Mọi sai khác so với PRD đã có lý do ghi trong `docs/decisions.md`, được tóm tắt lại ở §6 bên dưới. |

---

# 1. Giới thiệu chung

## 1.1. Mục đích & mô hình sản phẩm

Fuwa AMS là phần mềm quản lý chấm công doanh nghiệp, tích hợp trực tiếp với thiết bị phần cứng chấm công ZKTeco (SenseFace 4A — face + fingerprint) của Megatech Technology Solutions. Phần mềm thay thế sổ chấm công giấy bằng dữ liệu real-time cho ban lãnh đạo (DIRECTOR) và bộ phận nhân sự (HR), đồng thời cho phép nhân viên chấm công từ xa qua xác thực GPS khi được cấp quyền.

Sản phẩm triển khai theo mô hình **on-premise**: mỗi doanh nghiệp khách hàng có 1 bộ server độc lập (Docker Compose), dữ liệu tách biệt hoàn toàn giữa các khách hàng. Megatech bán trọn gói phần mềm kèm phần cứng ZKTeco cho khách hàng cuối.

## 1.2. Tech stack thực tế

Stack thực tế đã triển khai (đọc trực tiếp từ `docker-compose.yml`, `backend/requirements.txt`, `frontend/package.json` — không dùng số phiên bản mô tả chung chung trong PRD):

| Tầng | Công nghệ | Phiên bản chính xác |
| --- | --- | --- |
| Frontend | React + Vite + Tailwind CSS | `react@18.3.1`, `vite@5.4.10`, `tailwindcss@3.4.14` |
| Frontend — routing/state | React Router, Zustand | `react-router-dom@6.27.0`, `zustand@4.5.5` |
| Frontend — HTTP | Axios | `axios@1.7.7` |
| Frontend — biểu đồ | Recharts (RPT-06) | `recharts@3.10.0` |
| Frontend — bản đồ | Leaflet + react-leaflet (GPS-05) | `leaflet@1.9.4`, `react-leaflet@4.2.1` (ghim v4 vì v5 yêu cầu React 19) |
| Frontend — test | Vitest + Testing Library | `vitest@2.1.4`, `@testing-library/react@16.0.1` |
| Backend | FastAPI (Python) | `fastapi==0.110.0`, chạy trên `python:3.11-slim` (Docker), dev local dùng Python 3.12 |
| Backend — ORM/DB driver | SQLAlchemy 2.0 (async) + asyncpg | `sqlalchemy==2.0.27`, `asyncpg==0.29.0`, migration bằng `alembic==1.13.1` |
| Database | PostgreSQL | `postgres:16-alpine` |
| Cache/Queue | Redis + RQ (Redis Queue) + rq-scheduler | `redis:7-alpine`, `rq==1.16.2`, `rq-scheduler==0.13.1` |
| Auth | JWT (python-jose) + bcrypt (passlib) | `python-jose==3.3.0`, `passlib[bcrypt]==1.7.4` ghim kèm `bcrypt==4.0.1` (bcrypt ≥4.1 phá vỡ passlib 1.7.4, xem §6) |
| Excel import/export | openpyxl | `openpyxl==3.1.2` |
| Xử lý ảnh | Pillow | `Pillow==10.4.0` |
| Deploy | Docker Compose — 5 service: `postgres`, `redis`, `backend`, `worker` (RQ worker xử lý device event), `scheduler` (rq-scheduler chạy job cuối ngày) | — |

## 1.3. Đối tượng khách hàng

Megatech Technology Solutions bán/triển khai cho các doanh nghiệp vừa và nhỏ cần chấm công tự động, thay thế theo dõi thủ công. Mỗi khách hàng vận hành 1 installation riêng trên server của họ.

---

# 2. Vai trò người dùng & phân quyền

4 role hệ thống (`employees.role`, CHECK constraint `chk_employees_role`): **DIRECTOR**, **HR**, **EMPLOYEE**, **GUARD**. GUARD **không** có luồng đăng nhập JWT riêng — chỉ là nhãn vai trò gắn cho nhân viên bảo vệ, họ vẫn chấm công bình thường như mọi nhân viên khác qua thiết bị. Màn hình kiosk xác thực hoàn toàn tách biệt bằng `kiosk_token` (xem §4.10), không liên quan gì đến việc GUARD có tài khoản JWT hay không.

Ma trận phân quyền dưới đây đọc trực tiếp từ `require_role(...)` trong từng route (`backend/app/api/*.py`) — không suy diễn từ PRD:

| Module / Endpoint | DIRECTOR | HR | EMPLOYEE | GUARD (kiosk) |
| --- | :---: | :---: | :---: | :---: |
| Đăng nhập / đổi mật khẩu cá nhân (`/api/auth/login`, `/api/me/password`) | ✅ | ✅ | ✅ | — |
| Cấp kiosk token (`POST /api/auth/kiosk-token`) | ✅ | ❌ | ❌ | — |
| Dashboard summary | ✅ | ✅ | ❌ | ❌ |
| Chấm công — xem toàn công ty (`/api/attendance/daily`, `/calendar`) | ✅ | ✅ | chỉ của chính mình (tự filter `emp_id`) | ❌ |
| Xem chi tiết 1 bản ghi chấm công (`GET /api/attendance/{id}`) | ✅ | ✅ | chỉ bản ghi của chính mình (403 nếu khác) | ❌ |
| Sửa/thêm thủ công bản ghi chấm công (`PATCH`, `POST /manual`) | ✅ | ✅ | ❌ | ❌ |
| Chấm công remote GPS (`POST /remote-checkin`) | ✅ (nếu allow_remote) | ✅ (nếu allow_remote) | ✅ (nếu allow_remote) | — |
| Quản lý nhân viên — xem/sửa/tạo/reset password/import Excel | ✅ | ✅ | ❌ | — |
| Xóa (vô hiệu hóa) nhân viên | ✅ | ❌ | ❌ | — |
| Tạo NV role=DIRECTOR | ✅ | ❌ (403, xem §6) | — | — |
| Sửa/reset password/xóa NV role=DIRECTOR | ✅ | ❌ (403, xem §6) | — | — |
| Ca làm / Phòng ban / Cơ sở (CRUD) | ✅ | ✅ | ❌ | — |
| Thiết bị ZKTeco — xem/ping/sync-time/sync-users/event log | ✅ | ✅ | ❌ | — |
| Thêm thiết bị mới | ✅ | ❌ | — | — |
| Báo cáo (tháng/OT/trend/export Excel) | ✅ | ✅ | ❌ | — |
| Cài đặt — xem | ✅ | ✅ | ❌ | — |
| Cài đặt — sửa / upload logo | ✅ | ❌ | ❌ | — |
| Màn hình Kiosk (session/recent-events/employees/manual-attendance/visitor-log) | — | — | — | ✅ (bằng `kiosk_token`, không phải JWT) |
| Webhook ZKTeco (`/iclock/*`) | xác thực bằng `device_token`/serial number của chính thiết bị, không qua JWT | | | |

---

# 3. Danh sách đầy đủ tính năng đã triển khai

Ký hiệu trạng thái: **[PRD]** = đúng như PRD gốc mô tả · **[PRD+]** = có trong PRD nhưng nghiệp vụ chi tiết được bổ sung/làm rõ trong quá trình code (không có trong PRD) · **[MỚI]** = tính năng hoàn toàn không có trong PRD, được thêm sau khi phát hiện gap.

## 3.1. Xác thực & Phân quyền (§4.1 PRD)

| ID | Tính năng | Trạng thái |
| --- | --- | --- |
| AUTH-01 | Đăng nhập email/password, JWT access token (15 phút) + refresh token (7 ngày, cookie `fuwa_refresh` HttpOnly/SameSite=Strict) | [PRD+] — PRD chỉ ghi "7 ngày", access token 15 phút là quyết định triển khai |
| AUTH-02 | Phân quyền 4 role qua `require_role(...)` mỗi endpoint | [PRD] |
| AUTH-03 | Đăng xuất — blacklist access token còn hiệu lực trong Redis đến khi hết hạn tự nhiên | [PRD] |
| AUTH-04 | Đổi mật khẩu cá nhân (`PATCH /api/me/password`, mọi role) | [PRD+] endpoint chưa từng có trong API_Doc gốc, thêm theo gap |
| AUTH-05 | Reset mật khẩu (HR/Director reset cho NV khác), luôn trả `temp_password` trong response, gửi email nếu SMTP đã cấu hình | [PRD+] — không phụ thuộc SMTP như PRD ngụ ý |
| AUTH-06 | Kiosk token — UUID v4, không hết hạn theo JWT, cookie riêng `fuwa_kiosk_token` sống 10 năm | [PRD] |
| — | Refresh token bị thu hồi (revoke) khi: logout, đổi mật khẩu, reset password, vô hiệu hóa tài khoản | [MỚI] — phát hiện qua security review, không có trong PRD |
| — | Chặn dò email hợp lệ qua timing attack (luôn verify bcrypt kể cả khi email không tồn tại) | [MỚI] |

## 3.2. Dashboard (§4.2 PRD)

| ID | Tính năng | Trạng thái |
| --- | --- | --- |
| DASH-01 | KPI Cards: Tổng NV / Đúng giờ / Đi muộn / Làm remote | [PRD] |
| DASH-02 | Danh sách 10 lượt chấm công gần nhất | [PRD] |
| DASH-03 | Biểu đồ nhân sự theo phòng ban | [PRD] |
| DASH-04 | Grid ca đang áp dụng hôm nay + số NV mỗi ca | [PRD] |
| DASH-05 | Link "Xem tất cả" | [PRD] |
| DASH-06 | Banner cảnh báo NV chưa chấm công sau 30 phút vào ca (`late_no_checkin`) | [PRD+], chi tiết công thức ở §4.5 |
| — | Cache 30 giây (Redis) toàn bộ dashboard summary | [MỚI] — PRD/API_Doc có ghi nhưng brief ban đầu bỏ sót, bổ sung lại |

## 3.3. Lịch chấm công (§4.3 PRD)

CAL-01 đến CAL-06 đều đã triển khai đúng PRD: grid tháng, legend 5 trạng thái, điều hướng tháng, filter phòng ban/ca/nhân viên, click ô xem chi tiết (mở modal `AttendanceDetailModal` — xem §3.11). Riêng highlight cuối tuần (CAL-06) là CSS thuần, không có nghiệp vụ đặc biệt.

## 3.4. Chấm công — Daily Log (§4.4 PRD)

LOG-01 đến LOG-06 đã triển khai đủ. Riêng LOG-06 (xuất Excel theo ngày) **không có endpoint riêng** — dùng chung `GET /api/reports/monthly/export` với `start_date=end_date=ngày đó` (xem §6).

## 3.5. Quản lý Nhân viên (§4.5 PRD)

| ID | Tính năng | Trạng thái |
| --- | --- | --- |
| EMP-01..06 | Danh sách/thêm/sửa/soft-delete/Device User ID/remote flag | [PRD] |
| EMP-07 | Upload ảnh đại diện (`POST /api/employees/{id}/photo`, resize 400×400, ≤2MB, jpg/png) | [PRD+] |
| EMP-08 | Trang profile — click tên NV mở modal: mini calendar tháng + thống kê (đúng giờ/muộn/vắng/chưa HT/tổng công tháng đó) | [PRD] |
| EMP-09 | Import Excel hàng loạt — chi tiết ở §4.7 | [PRD], P2 trong PRD nhưng đã làm |

## 3.6. Ca làm, Phòng ban & Cơ sở (§4.6 PRD)

SHIFT-01..06 đầy đủ: CRUD ca làm (tên/giờ/dung sai/ngày làm việc/ca mặc định/ca qua đêm), CRUD phòng ban, CRUD cơ sở (đa cơ sở, mỗi cơ sở tọa độ GPS + bán kính riêng). Toàn bộ dùng soft-delete (`is_active=false`), không hard DELETE — nhất quán nguyên tắc "giữ lịch sử chấm công".

## 3.7. Báo cáo (§4.7 PRD)

| ID | Tính năng | Trạng thái |
| --- | --- | --- |
| RPT-01..03 | Tổng hợp tháng, filter phòng ban/NV, xuất Excel | [PRD] |
| RPT-04 | Chọn kỳ tùy chỉnh (`start_date`/`end_date` thay vì `month`/`year`) | [PRD] |
| RPT-05 | Báo cáo tăng ca (OT) — **không có công thức trong PRD gốc**, tự thiết kế khi brainstorm M4, chi tiết công thức ở §4.4 | [MỚI] |
| RPT-06 | Biểu đồ cột (đúng giờ/muộn/vắng) + đường (giờ OT) theo 6 tháng gần nhất, kèm bảng số liệu | [MỚI] — P2 trong PRD, đã làm |

## 3.8. Cài đặt hệ thống (§4.8 PRD)

SET-01, 02, 05 (thông tin công ty, lịch mặc định, timezone) là các cột trên bảng `companies`. SET-03 (upload logo) và SET-04 (SMTP) đã triển khai đầy đủ — SMTP cấu hình qua biến môi trường (`smtp_host`/`port`/`user`/`password`/`from`/`use_tls`), dùng cho email reset-password (không có UI nhập SMTP qua Settings page — chỉ qua `.env`).

## 3.9. Quản lý Thiết bị — ZKTeco (§4.9 PRD)

DEV-01..07 đầy đủ. DEV-08 (alert offline) chỉ hiển thị in-app dạng trạng thái Online/Offline trên bảng thiết bị (không có kênh cảnh báo riêng/email — xem §6). DEV-09 (enrollment vân tay/khuôn mặt từ web) **không triển khai** — nằm ngoài scope Phase 1 theo PRD §7, không phải gap phát sinh.

## 3.10. Màn hình Kiosk (§4.10 PRD)

KIOSK-01, 02, 04, 05, 06, 07 đầy đủ. **KIOSK-03 (cảnh báo blacklist) đã bị cắt khỏi scope Phase 1** — quyết định ghi trong `docs/decisions.md` (18/07/2026): PRD không định nghĩa rõ "blacklist" nghĩa là gì (danh sách nào, ai quản lý), dời sang Phase 2.

Đăng ký thủ công tại kiosk (KIOSK-04) tách thành 2 luồng riêng biệt hoàn toàn khác nhau — xem chi tiết ở §4.6.

## 3.11. Chấm công Remote — GPS (§4.11 PRD)

GPS-01 đến GPS-05 đầy đủ, bao gồm GPS-05 (map preview — Leaflet, thêm gần nhất trong dự án) — chi tiết công thức ở §4.3.

---

# 4. Nghiệp vụ logic chi tiết

## 4.1. Ca làm việc — cấu trúc, dung sai, ca qua đêm

Một ca làm (`shifts`) gồm: `start_time`/`end_time` (giờ trong ngày, không gắn ngày cụ thể), `tolerance_minutes` (số phút cho phép trễ, mặc định công ty là **10 phút** — `companies.default_tolerance_min`), `working_days` (mảng số 1–7, 1=Thứ 2…7=Chủ nhật — **không phải 0=Chủ nhật kiểu ISO thường gặp**), `is_overnight` (ca qua đêm), `is_default` (ca mặc định gán cho NV mới tạo — chỉ được phép có **đúng 1** ca `is_default=true` tại một thời điểm, enforce bằng partial unique index `uq_shifts_single_default`, không phải kiểm tra ở tầng ứng dụng).

**Ca qua đêm (`is_overnight=true`, VD "Ca tối" 20:00→08:00 hôm sau)** là phần nghiệp vụ dễ hiểu sai nhất trong toàn hệ thống. Nguyên tắc cốt lõi: **`attendance_records.date` luôn là ngày NHÂN VIÊN CHECK-IN**, không phải ngày check-out, bất kể ca có qua đêm hay không. Điều này áp dụng giống hệt nhau ở cả 3 nguồn tạo bản ghi (thiết bị ZKTeco, GPS remote, kiosk thủ công):

- Khi **check-out** đến (dù là sự kiện thiết bị `checkout`, gọi lại `POST /api/attendance/remote-checkin` lần 2, hay kiosk bấm "Check-out"), hệ thống **trước tiên tìm bản ghi đã có của ngày hôm nay**. Nếu không thấy, và ca này `is_overnight=true`, hệ thống **thử lại với ngày hôm qua** (`event_date - 1 ngày`) trước khi kết luận "chưa check-in, không thể check-out". Đây chính là cách một lượt check-in lúc 23:00 ngày 17 và check-out lúc 07:00 ngày 18 được ghép đúng vào **1 bản ghi duy nhất, ngày=17**, thay vì tạo nhầm 2 bản ghi riêng biệt hoặc bị lỗi "chưa check-in".
- Logic tra lùi 1 ngày này được cài đặt **lặp lại giống hệt nhau ở 3 nơi độc lập**: `process_device_event.py` (M2, xử lý ATTLOG), `attendance_service.remote_checkin` (M4, GPS), `kiosk_service.kiosk_manual_attendance` (M4, kiosk thủ công) — không dùng chung 1 hàm, vì mỗi luồng có ngữ cảnh khác nhau (event-based vs. session-based).
- **Job cuối ngày `finalize_daily_attendance`** (chạy 23:59 giờ Việt Nam mỗi ngày, xem §4.9) phải xử lý đúng: nếu đánh giá "hôm nay" cho một ca qua đêm mới bắt đầu lúc 20:00 tối nay, ca đó **chưa kết thúc** — không thể kết luận "vắng" khi NV còn chưa đến giờ check-out. Vì vậy job này **không đánh giá `today` cho ca qua đêm — mà đánh giá `yesterday`** (ngày ca đó *bắt đầu*, đã chắc chắn kết thúc vào khoảng 08:00 sáng nay). Đây là bug thật đã xảy ra và được sửa (whole-branch review M4, xem §6) — bản trước khi sửa tạo nhầm bản ghi "vắng" cho NV đang trong ca làm dở dang, khiến lần check-in thật lúc 00:30 sau đó bị hệ thống hiểu nhầm là *check-out* của bản ghi "vắng" giả đó (vì tra theo `check_out_time IS NULL`), làm mất vĩnh viễn dữ liệu check-in thật.
- **Chấm công thủ công (`type=manual`, HR nhập tay)** không có cơ chế tra lùi ngày tự động — HR tự chọn đúng `date`/ca khi tạo bản ghi.

## 4.2. Chấm công — 3 loại, 4 trạng thái

`attendance_records.type` ∈ {`onsite` (qua thiết bị ZKTeco), `remote` (GPS), `manual` (HR/kiosk nhập tay)}. `attendance_records.status` ∈ {`on_time`, `late`, `absent`, `incomplete`} — hàm dùng chung duy nhất `calculate_status(check_in_time, check_out_time, record_date, shift)` (`attendance_service.py`) quyết định trạng thái, được gọi từ **mọi** luồng tạo/sửa bản ghi (thiết bị, GPS, thủ công, kiosk, edit) — không có nơi nào tính lại logic riêng:

```
Nếu check_in_time là NULL       → "absent"
Nếu check_out_time là NULL      → "incomplete"   (bất kể giờ check-in sớm/muộn thế nào)
Ngược lại, so deadline = ngày-của-bản-ghi + shift.start_time + shift.tolerance_minutes (giờ VN, UTC+7):
    check_in_time ≤ deadline    → "on_time"
    check_in_time > deadline    → "late"
```

Điểm hay bị hiểu lầm: **`"incomplete"` được quyết định độc lập với on_time/late** — một bản ghi có check-in nhưng chưa check-out LUÔN là `"incomplete"`, kể cả khi giờ check-in rõ ràng là "đúng giờ" xét theo đồng hồ. Trạng thái on_time/late chỉ được tính (và có thể ghi đè lên `"incomplete"`) tại thời điểm check-out thực sự xảy ra.

**"Vắng" là trạng thái tổng hợp (synthesized), không lưu trong DB cho tới cuối ngày.** Khi xem lịch/log của "hôm nay" hoặc một ngày trong quá khứ mà nhân viên có ca làm hôm đó nhưng **chưa có bản ghi nào**, API tự tổng hợp một dòng ảo `status="absent", id=None` — dòng này **không tồn tại trong `attendance_records`** cho tới khi job `finalize_daily_attendance` chạy lúc 23:59 và ghi thật vào DB (chỉ khi vẫn chưa có bản ghi tại thời điểm đó). Vì `id=None`, các dòng "vắng ảo" này **không thể click xem chi tiết** (frontend chặn không gọi API khi `id` là null).

**Snapshot ca làm tại thời điểm chấm công**: `attendance_records.shift_id` là ca **tại lúc chấm công**, không tự cập nhật nếu HR đổi ca cho nhân viên sau đó. Hệ quả nghiệp vụ quan trọng: khi hiển thị log/lịch một ngày trong quá khứ, nếu **có bản ghi thật** — luôn hiển thị theo ca đã snapshot trên chính bản ghi đó (bất kể ca hiện tại của NV là gì); chỉ khi **không có bản ghi nào** mới dùng ca hiện tại của NV để quyết định có tổng hợp "vắng" hay không (NV có thể có nhiều bản ghi cùng ngày dưới các ca khác nhau nếu bị đổi ca giữa chừng — ràng buộc unique là `(employee_id, shift_id, date)`, không phải `(employee_id, date)`).

## 4.3. Chấm công Remote — GPS (GPS-01 → GPS-05)

Luồng `POST /api/attendance/remote-checkin` (nhân viên tự gọi qua trang `/remote-checkin` trên mobile browser):

1. Kiểm tra `employee.allow_remote == true` — nếu không, từ chối (`403 REMOTE_NOT_ALLOWED`).
2. Kiểm tra nhân viên đã được gán `office_id` và office đó đã có tọa độ GPS — thiếu 1 trong 2 đều từ chối rõ ràng (`OFFICE_NOT_ASSIGNED` / `OFFICE_NO_COORDINATES`), không bao giờ 500 âm thầm.
3. Tính khoảng cách bằng **công thức Haversine** giữa tọa độ NV gửi lên và tọa độ office, so với bán kính cho phép — bán kính lấy qua `resolve_gps_radius(office, company)`: **ưu tiên `office.gps_radius_meters` nếu có set riêng, nếu không thì fallback về `companies.gps_radius_meters`** (mặc định 100m khi seed lần đầu). Vượt bán kính → từ chối kèm số mét thực tế và giới hạn (`LOCATION_TOO_FAR`, trả cả `distance_meters`/`limit_meters` để hiển thị người dùng).
4. **1 endpoint dùng chung cho cả check-in và check-out** — PRD không mô tả remote check-out riêng, quyết định khi code: gọi lần đầu trong ngày/ca = check-in; gọi lần tiếp theo (đã có bản ghi, chưa có check_out) = check-out; gọi lần 3 trở đi = từ chối (`409 ALREADY_CHECKED_OUT`). Cùng logic tra-lùi-ngày-hôm-qua cho ca qua đêm như mô tả ở §4.1.
5. **Giới hạn đã biết, chấp nhận làm nợ kỹ thuật**: không có cơ chế chống double-submit (idempotency key) — nếu client gửi trùng request check-in (mạng chập chờn, double-tap), lần gọi thứ 2 sẽ bị hiểu nhầm thành check-out. Frontend chỉ giảm thiểu bằng cách disable nút trong lúc đang gọi API, không chống được retry ở tầng mạng.

**GPS-05 — Map preview** (bổ sung gần nhất, không có trong PRD gốc ngoài dòng mô tả 1 câu): khi xem chi tiết 1 bản ghi remote (`GET /api/attendance/{id}`), response có thêm field `location` (null nếu không phải remote hoặc chưa có tọa độ) chứa tọa độ check-in **và** tọa độ + bán kính geofence của office (dùng đúng `resolve_gps_radius`, không phải cột thô, để khớp chính xác với những gì GPS-02 đã thực sự dùng để validate). Frontend vẽ bằng Leaflet: pin xanh lá (`#2E7D32`) = vị trí chấm công, pin xanh dương (`#1E88E5`) + vòng tròn = cơ sở + bán kính cho phép — giúp HR/Director trực quan đánh giá lượt chấm công remote có hợp lý hay không. Không hiển thị vòng tròn độ chính xác GPS (`check_in_accuracy` có lưu nhưng không dùng trong map, quyết định lúc brainstorm để giữ map đơn giản).

## 4.4. Báo cáo — công thức tính giờ tăng ca (OT)

RPT-05 không có công thức nào trong PRD/API_Doc/ERD gốc — công thức dưới đây được tự thiết kế khi brainstorm M4 và là điểm **dễ gây hiểu lầm nhất** trong toàn bộ nghiệp vụ báo cáo:

```
Với mỗi bản ghi ĐÃ có đủ check_in_time VÀ check_out_time trong kỳ báo cáo:
  worked_hours = check_out_time - check_in_time (giờ)
  standard_hours = giờ chuẩn của ca (end_time - start_time, cộng thêm 24h nếu ca qua đêm)

  NẾU ngày của bản ghi NẰM TRONG working_days của ca (snapshot trên chính bản ghi):
      OT = max(0, worked_hours - standard_hours)
  NGƯỢC LẠI (NV đi làm vào ngày KHÔNG thuộc lịch làm việc của ca — VD đi làm cuối tuần với ca chỉ làm T2-T6):
      OT = TOÀN BỘ worked_hours     ← không trừ standard_hours!
```

Nhánh thứ 2 ("đi làm ngày nghỉ = toàn bộ giờ làm tính là OT") là quy tắc dễ bị nhầm tưởng là bug khi nhìn số liệu — một lượt chấm công 9 tiếng vào một ngày ngoài lịch làm việc của ca sẽ cho ra 9 giờ OT trọn vẹn, không phải phần dư so với ca chuẩn. Đây là quyết định nghiệp vụ có chủ đích (không phải lỗi tính toán): nếu công ty coi ngày đó là ngày nghỉ theo lịch ca, mọi giờ làm hôm đó đương nhiên là làm thêm ngoài lịch.

Báo cáo trend (RPT-06, biểu đồ 6 tháng) chỉ **tổng hợp lại** dữ liệu đã có từ báo cáo tháng (`get_monthly_report_cached`, có cache Redis 5 phút) và báo cáo OT (`get_overtime_report`, **không cache**) cho từng tháng trong 6 tháng gần nhất — không viết lại logic tính status/OT. Vòng lặp 6 tháng chạy **tuần tự**, cố ý không dùng `asyncio.gather` để chạy song song, vì tất cả dùng chung 1 `AsyncSession` theo request — `AsyncSession` không an toàn cho thao tác đồng thời trên cùng session.

## 4.5. Dashboard — cảnh báo vắng mặt (DASH-06)

`late_no_checkin` (banner đỏ trên Dashboard) đếm số nhân viên: **có ca làm việc hôm nay** (hoặc hôm qua, nếu ca đó qua đêm và vẫn chưa tới hạn đánh giá), **đã quá 30 phút kể từ giờ vào ca** mà **vẫn chưa có check_in_time nào**, **và chưa có bản ghi `status="absent"` được HR ghi nhận rõ ràng** (VD nhân viên đã xin nghỉ phép, HR tạo sẵn bản ghi vắng có ghi chú qua `POST /api/attendance/manual`). Điều kiện loại trừ cuối cùng này (NV đã có lý do được ghi nhận thì không tính vào banner cảnh báo) là quyết định sản phẩm bổ sung sau — PRD chỉ ghi "chưa có check_in_time nào", không phân biệt "vắng không rõ lý do" với "vắng đã xin phép"; mục đích thật của banner là *cảnh báo để hành động tìm người*, nên loại trừ trường hợp đã biết rõ lý do là hợp lý hơn.

## 4.6. Kiosk — 2 luồng đăng ký thủ công tách biệt

KIOSK-04 ("đăng ký thủ công") thực chất là **2 luồng nghiệp vụ hoàn toàn khác nhau**, PRD gộp chung 1 dòng mô tả nhưng phải tách ra khi code vì bản chất dữ liệu khác nhau:

- **Khách vãng lai** (người không có trong hệ thống — khách hàng, đối tác): bảo vệ nhập tên/CCCD/biển số qua `POST /api/kiosk/visitor-log`. Lưu vào bảng riêng **`visitor_logs`** — **không tạo `attendance_record`** vì đây không phải nhân viên.
- **Nhân viên quên thẻ/quên chấm công**: bảo vệ chọn NV có sẵn trong danh sách (`GET /api/kiosk/employees`, tìm theo tên, tối thiểu 2 ký tự, giới hạn 20 kết quả, **chỉ trong phạm vi office của chính kiosk đó** — xem bảo mật bên dưới) rồi gọi `POST /api/kiosk/manual-attendance` để tạo `attendance_record` với `type="manual"`, dùng cùng logic check-in/check-out toggle và tra-lùi-ca-qua-đêm như GPS remote.

**Phạm vi theo cơ sở (office scoping)** — phát hiện qua security review, không có trong thiết kế gốc: mỗi `kiosk_token` gắn với 1 `office_id`. Cả tìm kiếm nhân viên lẫn tạo bản ghi thủ công đều **bắt buộc** nhân viên thuộc đúng office của kiosk đó; nếu kiosk chưa gán office, **fail-closed** (trả rỗng/từ chối) thay vì lộ toàn bộ danh sách nhân viên công ty. Một kiosk bị lộ token chỉ có thể thao tác trong đúng 1 cơ sở của nó.

## 4.7. Quản lý nhân viên — Import Excel hàng loạt (EMP-09)

File `.xlsx` với 9 cột cố định theo thứ tự: *Họ tên, Email, Vai trò, Chức danh, Phòng ban, Ca làm, Cơ sở, Mã nhân viên (Device ID), Cho phép remote*. Giới hạn: **tối đa 500 dòng/lần, file ≤5MB**. Xử lý **từng dòng độc lập** — dòng lỗi (thiếu tên, phòng ban/ca/cơ sở không tồn tại theo tên, email trùng...) được ghi vào danh sách `errors` kèm số dòng và lý do, **không làm hỏng các dòng hợp lệ khác** trong cùng file. Mỗi nhân viên tạo thành công được **tự sinh mật khẩu tạm** (12 ký tự ngẫu nhiên), trả về trong response cùng email — HR tự thông báo cho từng người (không tự động gửi email hàng loạt).

**Nợ kỹ thuật đã biết, chấp nhận không sửa**: import 500 dòng gọi `create_employee` tuần tự, mỗi lần băm mật khẩu bằng bcrypt (~0.2–0.4 giây, đồng bộ, không dùng `asyncio.to_thread`) — một request import file lớn có thể chặn event loop 2–3 phút, ảnh hưởng mọi request khác đang chạy cùng worker (kể cả kiosk check-in real-time). Chưa sửa vì ảnh hưởng dùng chung với mọi endpoint tạo/reset mật khẩu, ngoài phạm vi 1 sub-project.

## 4.8. Audit log — bất biến (immutable)

Mọi thao tác **sửa/thêm thủ công** bản ghi chấm công (`PATCH /api/attendance/{id}`, `POST /api/attendance/manual`) đều ghi vào `audit_logs` (snapshot trước/sau dạng JSONB, ai sửa, IP, user-agent, thời điểm). Bảng này bị **thu hồi quyền DELETE** của chính DB user mà ứng dụng dùng để kết nối (`REVOKE DELETE ON audit_logs FROM CURRENT_USER`, áp dụng bằng migration) — kể cả chủ sở hữu bảng cũng không xóa được qua kết nối ứng dụng, nhằm chống giả mạo lịch sử chỉnh sửa. **Không revoke UPDATE** (khác với ý định ban đầu là revoke cả 2) vì ràng buộc `ON DELETE SET NULL` của `changed_by → employees.id` cần quyền UPDATE nội bộ khi một nhân viên bị xóa cứng (dù thực tế ứng dụng chỉ soft-delete, nhưng test cleanup có hard-delete) — đây là giới hạn bảo mật đã biết và chấp nhận (yếu hơn bất biến hoàn toàn, nhưng đủ chống xóa trắng dữ liệu).

## 4.9. Job nền — xử lý event thiết bị & tổng kết cuối ngày

Hai job chạy qua **RQ (Redis Queue)**, tách khỏi luồng request HTTP:

- **`process_device_event`** — mỗi dòng ATTLOG thiết bị gửi lên qua `POST /iclock/cdata` được lưu ngay vào `device_events` (raw, không bao giờ xóa) rồi **enqueue vào RQ sau khi commit** (worker là process riêng, không thấy được transaction chưa commit). Worker map `device_user_id` → nhân viên, áp dụng logic ca qua đêm/tra-lùi-ngày như §4.1, và xử lý race condition khi 2 event gần như đồng thời (bọc insert trong try/except `IntegrityError`, nếu vi phạm unique thì rollback rồi UPDATE thay vì tạo trùng).
- **`finalize_daily_attendance`** — chạy theo lịch cron **23:59 giờ Việt Nam mỗi ngày** (`59 16 * * *` UTC, vì Việt Nam không có DST nên offset cố định UTC+7 không bao giờ lệch), đăng ký qua `rq-scheduler`, tự hủy job cũ trước khi đăng ký lại (idempotent — restart container không tạo trùng lịch). Với mỗi nhân viên active có ca làm: nếu ca thường → đánh giá `today`; nếu ca qua đêm → đánh giá `yesterday` (xem §4.1). Nếu chưa có bản ghi nào cho ngày đó → tạo `status="absent"`. Nếu có bản ghi (check-in nhưng chưa check-out) → **không đổi gì**, giữ nguyên `"incomplete"` (đã đúng theo `calculate_status`, job không cần làm gì thêm).

Múi giờ Việt Nam (`Asia/Ho_Chi_Minh`, UTC+7, không DST) được **hardcode** trong toàn bộ backend (không đọc động từ `companies.timezone`) — quyết định đơn giản hóa hợp lý cho Phase 1 vì mọi triển khai hiện tại đều tại Việt Nam.

---

# 5. Xác thực dữ liệu ATTLOG từ thiết bị ZKTeco

`POST /iclock/cdata` (ADMS push protocol): mỗi dòng ATTLOG dạng `user_id\tdatetime\tstatus\tverify_mode`, trong đó `status="0"` → check-in, khác `"0"` → check-out; `verify_mode` map sang `face`/`fingerprint`/`card`/`password` (0/1/3/15). Giờ trong ATTLOG là **giờ địa phương Việt Nam** (theo `TimeZone=7` trong handshake), được parse gắn `ZoneInfo("Asia/Ho_Chi_Minh")` rồi convert sang UTC trước khi lưu — nếu lưu naive datetime thẳng vào cột `TIMESTAMPTZ` mà không gắn tz, driver hiểu nhầm là UTC, lệch 7 tiếng, tính sai on_time/late cho **mọi** bản ghi (bug từng được phát hiện và sửa sớm ở M2).

Command queue (`device_commands`, ID kiểu `SERIAL INTEGER` vì ADMS yêu cầu CommandID là số nguyên) cho phép server gửi lệnh xuống thiết bị (đồng bộ giờ, đồng bộ danh sách nhân viên) — thiết bị nhận lệnh qua heartbeat `GET /iclock/getrequest`, báo kết quả qua `POST /iclock/devicecmd` (có kiểm tra `cmd.device_id == device.id` để 1 thiết bị không thể đánh dấu hoàn thành lệnh của thiết bị khác qua đoán ID tuần tự).

---

# 6. Các thay đổi/quyết định so với PRD gốc

Tóm tắt có tổ chức từ `docs/decisions.md` (135 dòng, đầy đủ chi tiết kỹ thuật ở đó — đây chỉ là bản tóm lược theo module để tra cứu nhanh):

**Chấm công / GPS:**
- EMPLOYEE được phép tự xem chấm công của chính mình qua `/api/attendance/daily`/`/calendar` (tự động filter theo `emp_id`, không cần PRD yêu cầu endpoint riêng `/api/me/*` cho việc này).
- Remote check-in dùng chung 1 endpoint cho cả check-in/check-out (PRD chỉ mô tả check-in).
- `attendance_records` được chuyển từ mốc M3 (theo kế hoạch ban đầu) sang M2 — vì xử lý ATTLOG (cốt lõi M2) không thể hoàn chỉnh nếu thiếu bảng lưu kết quả.
- Ca qua đêm: quy tắc snapshot ngày theo lúc check-in + tra lùi 1 ngày khi check-out/finalize (chi tiết §4.1) — hoàn toàn không có trong tài liệu gốc, tự thiết kế.
- Test-code bug (không phải bug ứng dụng) đã sửa nhiều lần: status "incomplete" bị assert nhầm thành "on_time"/"late" ngay sau check-in-only (ERD mới là nguồn đúng).

**Kiosk:**
- Tách "khách vãng lai" (bảng `visitor_logs` mới) khỏi "NV quên thẻ" (`attendance_records` type=manual) — PRD gộp chung.
- KIOSK-03 (cảnh báo blacklist) cắt khỏi Phase 1 vì PRD không định nghĩa rõ.
- Bổ sung phạm vi theo `office_id` cho tìm kiếm NV + tạo bản ghi thủ công (phát hiện qua security review, không có trong thiết kế gốc) — chống lộ dữ liệu toàn công ty qua 1 kiosk bị compromise.
- Yêu cầu triển khai bắt buộc: kiosk phải chạy qua HTTPS ở production (cookie `Secure` không được nới lỏng) — không có trong tài liệu nào trước đó.

**Nhân viên / Auth:**
- HR bị chặn tạo/sửa/reset-password/xóa tài khoản DIRECTOR (lỗ hổng leo quyền phát hiện qua whole-branch review, không có trong PRD).
- Refresh token bị thu hồi khi đổi/reset mật khẩu hoặc vô hiệu hóa NV; `refresh_access_token` kiểm tra `is_active`.
- Reset password luôn trả `temp_password` trong response, không phụ thuộc SMTP đã cấu hình hay chưa.
- Email/role validate chặt (Pydantic `EmailStr`/`Literal`) — PRD không đặc tả mức này.
- Import Excel: sinh mật khẩu tạm tự động, xử lý lỗi từng dòng độc lập (không có công thức trong PRD, P2 gốc).

**Báo cáo:**
- RPT-05 (OT) và endpoint `GET /api/reports/overtime` hoàn toàn mới — công thức tự thiết kế (chi tiết §4.4).
- `export_monthly` bổ sung `emp_id` để nhất quán với endpoint JSON song song (API_Doc gốc thiếu tham số này không rõ lý do).
- Dashboard summary + monthly report đều bổ sung cache Redis (30s/5 phút) — API_Doc có ghi "cache" nhưng brief lúc code bỏ sót, bổ sung lại đúng theo tài liệu.

**Thiết bị / Bảo mật:**
- Chặn `ping_device` trỏ vào địa chỉ loopback/link-local/multicast (chống SSRF dùng endpoint ping làm oracle dò cổng nội bộ) — vẫn cho phép dải LAN riêng (RFC1918) vì đó là cách ZKTeco thực tế kết nối.
- `audit_logs` bị revoke quyền DELETE từ chính DB user ứng dụng (không revoke UPDATE, vì lý do ràng buộc FK — xem §4.8).
- Giới hạn `per_page` cho các endpoint phân trang (chống resource-exhaustion).

**Timezone/hạ tầng:**
- Toàn bộ giờ Việt Nam hardcode `Asia/Ho_Chi_Minh` (không đọc động từ `companies.timezone`).
- `bcrypt` ghim cứng version `4.0.1` (không dùng bản mới nhất) vì không tương thích `passlib==1.7.4`.
- `redis` service publish port `127.0.0.1:6379` để test suite trên host kết nối được (chỉ bind loopback, không mở ra ngoài).

---

# 7. Nợ kỹ thuật / vấn đề đã biết (chưa sửa, có chủ đích)

Toàn bộ đã được ghi nhận và đánh giá không chặn merge (reviewer xác nhận "Ready to merge: Yes" trong mọi trường hợp dưới đây) — liệt kê lại để tránh bị hiểu nhầm là bug chưa phát hiện:

1. **Import Excel chặn event loop** — bcrypt đồng bộ trong vòng lặp tuần tự tới 500 dòng (§4.7). Cân nhắc `asyncio.to_thread` nếu import file lớn (~500 dòng) trở thành thao tác thường xuyên trong thực tế.
2. **Trang Báo cáo luôn gọi API trend ngay khi mount**, kể cả khi người dùng chỉ xem tab "Tổng hợp" chưa từng mở tab "Biểu đồ" — 6 lần tính overtime không cache mỗi lần tải trang. Đề xuất: defer fetch tới khi tab "Biểu đồ" thực sự được mở; `React.lazy` cho phần chart để giảm bundle ban đầu.
3. **`get_settings`/`get_dashboard_summary` dùng `scalar_one()` cho bảng `companies`** — nếu installation nào đó có 0 dòng `companies` (không nên xảy ra vì seed data luôn tạo 1 dòng, nhưng không có ràng buộc DB nào ép buộc đúng 1 dòng), endpoint sẽ crash 500 thay vì lỗi rõ ràng.
4. **`Table.jsx` component dùng chung** — hàng "vắng tổng hợp" (`id=null`) trên trang Chấm công vẫn hiển thị con trỏ "có thể click" dù click vào không có tác dụng gì (chỉ áp dụng khi trang đó bật `onRowClick`).
5. **Không có test cho trường hợp office có `latitude` set nhưng `longitude` null** theo chiều ngược lại (chỉ test `longitude=null`, chưa test `latitude=null`) — hành vi code đã đúng cho cả 2 chiều (dùng `and`), chỉ là thiếu 1 test case, không phải thiếu logic.
6. **Hàng chấm công mới (click mở modal chi tiết) chưa có khả năng tiếp cận bằng bàn phím** (không có `role="button"`/`tabIndex`) — nhất quán với cách `Calendar.jsx` vốn đã làm từ trước, chưa từng được thiết kế lại cho accessibility.
7. **`_parse_time` bị viết trùng lặp** giữa `settings_service.py` và `shift_service.py` — trùng lặp nhỏ, chưa đáng để trừu tượng hóa thành helper dùng chung.
8. **Chuỗi giờ sai định dạng** (VD `"9-30"` thay vì `"08:30"`) khi tạo/sửa ca hoặc cài đặt vẫn crash 500 không kiểm soát thay vì trả lỗi 4xx rõ ràng — lỗi có sẵn từ trước, chưa ai gặp trong thực tế.
9. **`test_e2e_smoke.py`** (1 test chạy RQ worker thật trong subprocess) môi trường-phụ-thuộc, thường bị loại trừ (`--deselect`) khỏi lần chạy full suite tiêu chuẩn của dự án — không phản ánh lỗi ứng dụng, mà là giới hạn của môi trường dev cụ thể.

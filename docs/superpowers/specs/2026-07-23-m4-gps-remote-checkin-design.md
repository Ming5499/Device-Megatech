# M4 — GPS Remote Check-in + Finalize Daily Attendance — Design

**Ngày:** 2026-07-23
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

M1-M3 đã hoàn thành: nền tảng auth/RBAC/CRUD, quản lý thiết bị + tích hợp ZKTeco (chấm công onsite qua thiết bị), và admin console (dashboard/lịch/log/chỉnh sửa/chấm tay/thiết bị). Còn thiếu 2 mảnh để hoàn thiện vòng đời chấm công: (1) nhân viên tự chấm công từ xa qua GPS (cho nhân viên không dùng thiết bị ZKTeco), và (2) tự động đóng trạng thái cuối ngày cho các bản ghi chưa hoàn tất.

Đây là sub-project đầu tiên của milestone M4 (các phần còn lại — Reports/Excel, Kiosk, file upload — là các sub-project riêng, thiết kế sau).

**Ngoài scope của spec này:**
- EMPLOYEE self-service đầy đủ (xem lịch/log cá nhân) — vẫn hoãn, sẽ là sub-project riêng. Trang `/remote-checkin` trong spec này là ngoại lệ tối thiểu, không phải một phần của self-service đầy đủ.
- Kiosk, Reports/Excel, file upload photo/logo — sub-project M4 khác.
- Docker/Nginx production wiring ngoài phạm vi `docker-compose.yml`'s `scheduler` service mới — deploy SOP validation là M5.

## 1. Backend — `POST /api/attendance/remote-checkin`

Contract đã có sẵn trong `docs/API_Doc_Fuwa_AMS_v1.0.md` §4.3 — dùng làm nguồn sự thật cho request/response shape:

```
Request:  { "latitude": 16.0678, "longitude": 108.2208, "accuracy": 12.5 }
Response 200: { "id", "status", "action": "check_in"|"check_out", "check_in_time", "check_out_time", "distance_meters", "office" }
Errors:
  403 REMOTE_NOT_ALLOWED     — employee.allow_remote == false
  403 LOCATION_TOO_FAR       — { distance_meters, limit_meters }
  409 ALREADY_CHECKED_OUT    — lần gọi thứ 3 trở lên trong cùng ca/ngày
  404 OFFICE_NOT_ASSIGNED    — employee.office_id là null (gap mới, log vào decisions.md)
```

**Files:**
- Modify: `backend/app/services/attendance_service.py` — thêm `haversine_distance_meters(lat1, lng1, lat2, lng2) -> float`, `resolve_gps_radius(office, company) -> int`, `remote_checkin(db, employee, latitude, longitude, accuracy, request) -> dict`
- Modify: `backend/app/api/attendance.py` — thêm route `POST /manual` đã có, thêm mới `POST /remote-checkin`
- Modify: `backend/app/schemas/attendance.py` — thêm `RemoteCheckinRequest {latitude: float, longitude: float, accuracy: float}`

**Logic `remote_checkin`** (mirror `backend/app/jobs/process_device_event.py`'s toggle+overnight+race-safe-upsert pattern, viết lại async — không tái dùng trực tiếp vì job dùng `SyncSessionLocal`, API dùng `AsyncSession`, hai session API khác nhau):
1. `employee.allow_remote` phải `true`, nếu không → 403 `REMOTE_NOT_ALLOWED`.
2. `employee.office_id` phải có, nếu không → 404 `OFFICE_NOT_ASSIGNED`.
3. Tính khoảng cách Haversine giữa (latitude, longitude) và office's (latitude, longitude). Bán kính = `office.gps_radius_meters` nếu có, else `company.gps_radius_meters` (company = dòng duy nhất trong bảng `companies`, đúng kiến trúc on-premise 1-khách-hàng-1-server). Vượt bán kính → 403 `LOCATION_TOO_FAR` kèm `distance_meters`/`limit_meters`.
4. Tìm `attendance_record` theo (employee_id, shift_id, ngày hôm nay VN-local). Nếu không có và ca là `is_overnight` và đang gọi lúc đầu ngày → thử tìm record ngày hôm qua (mirror job's overnight lookback).
5. Chưa có record → tạo mới, `check_in_time` = now, `type='remote'`, `status` tính qua `calculate_status()` (tái dùng nguyên hàm — pure function, không I/O, đã dùng chung ở mọi nơi từ M2 Task 9).
6. Có record, chưa `check_out_time` → set `check_out_time` = now, tính lại `status`. `action` trả về `"check_out"`.
7. Có record, đã đủ cả 2 → 409 `ALREADY_CHECKED_OUT`.
8. Race-safe: catch `IntegrityError` trên insert (đụng `uq_attendance_per_shift_day`), rollback, re-fetch, áp dụng lại như update thay vì lỗi (mirror job's pattern).
9. Không ghi `audit_logs` — đây là hành động tự thân của nhân viên, không phải admin chỉnh sửa hộ (khác PATCH/manual, vốn ghi audit vì admin thao tác thay người khác).

## 2. `finalize_daily_attendance` job + RQ Scheduler

**Files:**
- Create: `backend/app/jobs/finalize_daily_attendance.py` — sync job (chạy trong RQ worker, giống `process_device_event.py`)
- Create: `backend/app/jobs/scheduler_registration.py` (hoặc script tương đương) — đăng ký job định kỳ vào RQ Scheduler lúc container `scheduler` khởi động
- Modify: `backend/requirements.txt` — thêm `rq-scheduler`
- Modify: `docker-compose.yml` — thêm service `scheduler` mới (build giống `worker`, command khác — chạy script đăng ký rồi giữ tiến trình sống để RQ Scheduler polling)

**Logic**: chạy 23:59 giờ VN mỗi ngày. Duyệt nhân viên active có `shift_id`; với mỗi người, nếu hôm nay là ngày làm việc theo `shift.working_days`:
- Không có `attendance_record` cho hôm nay → tạo record `status='absent'`, `type='onsite'`.
- Có record nhưng `check_out_time` là null → không cần update (status đã tự là `incomplete` qua `calculate_status`, giữ nguyên theo đúng decision gốc).

## 3. Frontend — `/remote-checkin`

**Files:**
- Create: `frontend/src/api/attendance.js` (append — file đã có từ M3-frontend, thêm hàm `postRemoteCheckin`)
- Create: `frontend/src/pages/RemoteCheckin.jsx`
- Modify: `frontend/src/router.jsx` — thêm route `/remote-checkin` **ngoài** `AppShell`, vẫn trong `ProtectedRoute`

Route đứng độc lập ngoài AppShell (không sidebar 6 trang quản trị — EMPLOYEE không nên thấy Employees/Organization/Devices). Layout tối giản: header nhỏ + 1 nút "Chấm công" lớn. Bấm nút → `navigator.geolocation.getCurrentPosition()` lấy lat/lng/accuracy → gọi `postRemoteCheckin` → hiển thị kết quả (giờ vào/ra, khoảng cách, trạng thái) hoặc lỗi (message tiếng Việt từ backend). Xử lý case trình duyệt từ chối quyền định vị (`GeolocationPositionError`) bằng thông báo rõ ràng, không phải lỗi API chung chung.

## 4. Testing

Backend: pytest, TDD như mọi task trước — test Haversine (khoảng cách đã biết giữa 2 toạ độ thực), test luồng check-in→check-out 2 lần gọi, test overnight lookback, test cả 4 mã lỗi, test race-safe upsert (giống `test_process_device_event.py`'s pattern). Frontend: Vitest + RTL, mock `navigator.geolocation` (test cả success path và permission-denied path).

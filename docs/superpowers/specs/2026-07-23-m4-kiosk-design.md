# M4 — Kiosk (Màn hình bảo vệ) — Design

**Ngày:** 2026-07-23
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

M4's 2 sub-project đầu (GPS remote check-in + finalize job; Reports + Excel export) đã hoàn thành và merge vào `master`. Đây là sub-project thứ 3: màn hình kiosk cho bảo vệ tại cổng — đăng ký khách vãng lai và chấm công hộ nhân viên quên thẻ. `kiosk_tokens`/`visitor_logs` đã có đầy đủ trong `docs/fuwa_ams_erd.sql` (thêm 2026-07-18) và toàn bộ 4 endpoint kiosk đã có trong `docs/API_Doc_Fuwa_AMS_v1.0.md` §9 — sub-project này là hiện thực hóa những gì đã đặc tả, không thêm tính năng mới ngoài spec gốc (trừ các gap dưới đây).

**Ngoài scope của spec này:**
- File upload (ảnh đại diện NV, logo công ty) — sub-project M4 khác, để sau.
- KIOSK-03 (cảnh báo blacklist) — đã cắt khỏi Phase 1 (decision 2026-07-18).
- Đóng gói/mua sắm phần cứng màn hình cảm ứng vật lý — ngoài phạm vi phần mềm.

## Gap: 4 điểm chưa rõ trong tài liệu gốc, đã brainstorm và chốt

**Gap 1 — cookie HttpOnly được set thế nào?** ERD ghi "Lưu trong cookie HttpOnly, không expire", response tạo token trả về `setup_url` dạng `https://domain/kiosk?t=a1b2c3d4...` — nhưng cookie HttpOnly chỉ server mới set được (qua `Set-Cookie`), JS frontend không set được. API_Doc không có endpoint nào "đổi token trên URL thành cookie". → **Decision:** thêm endpoint mới `GET /api/kiosk/session?t=<token>` — validate token thô, set cookie `fuwa_kiosk_token` (HttpOnly) qua response, redirect về `/kiosk`. Frontend gọi 1 lần duy nhất khi phát hiện `?t=` trên URL của chính nó.

**Gap 2 — `GET /api/kiosk/recent-events` lọc sự kiện theo gì?** `kiosk_tokens` có cả `device_id` và `office_id`, đều nullable độc lập. → **Decision:** bắt buộc `device_id` khi tạo token (đúng ý ERD comment "Thiết bị ZKTeco mà kiosk screen này monitor"); `office_id` tự lấy từ `device.office_id` nếu không truyền. `recent-events` lọc chặt theo `kiosk_token.device_id`.

**Gap 3 — `manual-attendance`'s `action` không có xử lý xung đột.** API_Doc chỉ định nghĩa 1 mã lỗi (404 khi `employee_id` không tồn tại/không active) — không nói gì về gọi `check_in` khi đã check-in, hoặc `check_out` khi chưa check-in/đã check-out. → **Decision:** `action` tường minh do bảo vệ chọn (không suy luận toggle như `remote_checkin`) — an toàn hơn về race/double-submit. Thêm 2 mã lỗi mới: `409 ALREADY_CHECKED_IN`, `404 NOT_CHECKED_IN`; dùng lại `409 ALREADY_CHECKED_OUT` đã có từ GPS remote check-in.

**Gap 4 — không có endpoint nào để bảo vệ tìm/chọn nhân viên cho `manual-attendance`.** `GET /api/employees` yêu cầu JWT DIRECTOR/HR, kiosk_token không gọi được. Section 9's note "Scope giới hạn chỉ đọc" ngụ ý vẫn nên có quyền đọc, chỉ giới hạn phạm vi. → **Decision:** thêm endpoint mới `GET /api/kiosk/employees?q=<tên>` (kiosk_token auth), chỉ trả `id/full_name/photo_url/department` của NV active — đủ cho UI tìm-và-chọn, không lộ dữ liệu nhạy cảm (lương, email, SĐT...).

*(Ghi lại đầy đủ cả 4 gap vào `docs/decisions.md` khi viết implementation plan.)*

## 1. Database

**Files:**
- Create: `backend/migrations/versions/0004_kiosk.py` — Alembic migration tạo `kiosk_tokens` + `visitor_logs`, đúng y hệt `docs/fuwa_ams_erd.sql` §11-12 (không đổi schema, chỉ hiện thực hóa).
- Create: `backend/app/models/kiosk_token.py`, `backend/app/models/visitor_log.py`.

## 2. Backend — Auth & Kiosk API

**Files:**
- Modify: `backend/app/api/deps.py` — thêm `get_kiosk_context(fuwa_kiosk_token: str | None = Cookie(default=None), db) -> KioskToken`. Không có/sai/`is_active=false` → `AppError(401, "INVALID_KIOSK_TOKEN", ...)`. Cập nhật `last_used_at = now()` mỗi lần gọi thành công.
- Modify: `backend/app/api/auth.py` — thêm `POST /api/auth/kiosk-token` (`Depends(require_role("DIRECTOR"))`), khớp vị trí API_Doc §2.4. Body `{device_id, office_id?}`, response `{kiosk_token, setup_url}`.
- Create: `backend/app/services/kiosk_service.py`:
  - `create_kiosk_token(db, device_id, office_id, created_by) -> dict` — sinh token bằng `secrets.token_urlsafe(32)`, `office_id` = tham số nếu có, else `device.office_id`.
  - `get_recent_events(db, kiosk, limit=20) -> list[dict]` — join `device_events` (lọc `device_id == kiosk.device_id`, `event_time desc`, `limit`) → `attendance_records` (qua `source_event_id`) → `employees`/`departments`. Trả `employee_name/photo_url/department/check_in_time/status/status_label/verify_mode`. Chỉ record có `source_event_id` (check-in thật từ thiết bị) — không hiện `manual`/`remote`.
  - `create_visitor_log(db, kiosk, visitor_name, id_number, vehicle_plate, purpose) -> dict` — insert `visitor_logs`, không đụng `attendance_records`.
  - `kiosk_manual_attendance(db, kiosk, employee_id, action: Literal["check_in","check_out"]) -> dict` — employee không tồn tại/không active → `404 NOT_FOUND`; không có `shift_id` → `404 NOT_FOUND` (dùng chung code, chi tiết trong message); tìm record hôm nay (VN-local) theo `(employee_id, shift_id, date)`, overnight lookback giống `remote_checkin`/`process_device_event`. `action=check_in`: đã có `check_in_time` → `409 ALREADY_CHECKED_IN`; else tạo/set `check_in_time=now`, `type='manual'`, `status=calculate_status(...)`. `action=check_out`: chưa có record hoặc `check_in_time is None` → `404 NOT_CHECKED_IN`; đã có `check_out_time` → `409 ALREADY_CHECKED_OUT`; else set `check_out_time=now`, tính lại status. Không audit log (giống `remote_checkin` — hành động tại hiện trường, không phải admin sửa dữ liệu qua UI quản trị).
  - `list_kiosk_employees(db, q: str | None) -> list[dict]` — `is_active=True`, `full_name ILIKE '%q%'` nếu có `q`, trả tối thiểu field.
- Create: `backend/app/api/kiosk.py` (router `/api/kiosk`):
  - `GET /session?t=<token>` — validate token thô trực tiếp (không qua `get_kiosk_context`, vì cookie chưa tồn tại lúc này), set cookie `fuwa_kiosk_token` (`httponly=True, samesite="strict", secure=not settings.debug`, không có `max_age` — "không expire"), trả JSON `{"success": true}`. **Không HTTP redirect** — `/kiosk` là route phía frontend (SPA), trình duyệt đã load sẵn `Kiosk.jsx` khi vào URL có `?t=`; `Kiosk.jsx` tự gọi endpoint này qua axios (`withCredentials: true`, pattern đã dùng cho cookie `fuwa_refresh`), nhận cookie qua response header, rồi tự xóa `?t=` khỏi URL (`history.replaceState` hoặc tương đương) và chuyển sang UI chính — không phải trình duyệt điều hướng qua redirect thật.
  - `GET /recent-events` (`Depends(get_kiosk_context)`, param `limit` default 20 max 50).
  - `POST /visitor-log` (`Depends(get_kiosk_context)`).
  - `POST /manual-attendance` (`Depends(get_kiosk_context)`).
  - `GET /employees` (`Depends(get_kiosk_context)`, param `q` optional).
- Modify: `backend/app/main.py` — đăng ký `kiosk_router`.

## 3. Frontend — Kiosk screen

**Files:**
- Create: `frontend/src/api/kiosk.js` — `bootstrapKioskSession(token)`, `getRecentEvents()`, `postVisitorLog(payload)`, `searchKioskEmployees(q)`, `postKioskManualAttendance(payload)`.
- Create: `frontend/src/pages/Kiosk.jsx` — route **công khai, đứng ngoài `ProtectedRoute`** (như `/login`, khác `/remote-checkin` vốn vẫn cần JWT) vì dùng cookie riêng, không JWT.
- Modify: `frontend/src/router.jsx` — thêm `{ path: '/kiosk', element: <Kiosk /> }` ở top-level, ngoài `ProtectedRoute`.

**Logic `Kiosk.jsx`:** load lần đầu, nếu URL có `?t=` → gọi `bootstrapKioskSession` → xóa query param, reload state. Sau đó `useEffect` poll `getRecentEvents()` mỗi 5s (feed check-in gần nhất, ảnh đại diện + trạng thái). 2 luồng thao tác qua nút lớn full-screen: "Đăng ký khách" (form visitor_name/id_number/vehicle_plate/purpose) và "NV quên thẻ" (ô tìm kiếm gọi `searchKioskEmployees`, chọn NV, chọn Check-in/Check-out, gọi `postKioskManualAttendance`, hiện kết quả/lỗi rõ ràng theo từng mã lỗi). Nếu `getRecentEvents()` trả 401 `INVALID_KIOSK_TOKEN` → hiện màn hình lỗi "Kiosk chưa được thiết lập, liên hệ IT", không crash.

## 4. Frontend — Tạo Kiosk Token (Devices page)

**Files:**
- Modify: `frontend/src/pages/Devices.jsx` — thêm nút "Tạo Kiosk Token" mỗi device row (chỉ hiện khi `currentRole === 'DIRECTOR'`, pattern đã có sẵn trong file). Bấm → gọi `POST /api/auth/kiosk-token`, mở `Modal` hiện `kiosk_token`/`setup_url` để copy.
- Modify: `frontend/src/api/devices.js` — thêm `createKioskToken(deviceId)`.

## 5. Testing

Backend: pytest thật — `get_kiosk_context` reject token sai/inactive; `create_kiosk_token` auto-derive `office_id`; `recent-events` chỉ lọc đúng `device_id` của kiosk đó (test 2 kiosk khác device, xác nhận không lẫn); `visitor-log` không tạo `attendance_record`; cả 3 nhánh lỗi `manual-attendance` (`ALREADY_CHECKED_IN`/`NOT_CHECKED_IN`/`ALREADY_CHECKED_OUT`) + overnight lookback (mirror `test_remote_checkin_overnight_checkout_updates_previous_day_record`); `employees` search filter; toàn bộ route yêu cầu `require_role("DIRECTOR")` cho tạo token.

Frontend: Vitest + RTL — mock `?t=` bootstrap flow (gọi đúng 1 lần, xóa query param sau khi xong), polling `recent-events` (dùng `vi.useFakeTimers`), cả 2 form (visitor-log, manual-attendance với từng nhánh lỗi), màn hình lỗi khi token invalid.

# Remote Check-in v2 — Đa địa điểm, chờ duyệt, selfie — Design

**Ngày:** 2026-07-27
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

M4's remote check-in (`docs/superpowers/specs/2026-07-23-m4-gps-remote-checkin-design.md`) hiện chỉ so khoảng cách nhân viên với **1 office cố định** (`employee.office_id`), và **từ chối cứng** (`403 LOCATION_TOO_FAR`, không tạo `attendance_record`) nếu ngoài bán kính. Review lại hệ thống chấm công Odoo cũ mà Fuwa AMS thay thế (`docs/zkteco/ATTENDANCE_SUITE_REVIEW.md` + ảnh flow `docs/zkteco/chấm công từ xa/*.jpg`) cho thấy 2 vấn đề thực tế với cách làm hiện tại:

1. Nhân viên đi công tác hợp lệ nhưng ở ngoài bán kính (VD: gặp khách hàng) **không có cách nào chấm công được** — bị chặn hoàn toàn, HR không hề biết để xử lý tay.
2. GPS một mình dễ giả (mock location) — không có bằng chứng hình ảnh nào đi kèm.

Đồng thời, review cũng chỉ ra 1 lỗi nghiêm trọng trong cách Odoo cũ xử lý "đa địa điểm": nhân viên tự đăng ký địa điểm mới có hiệu lực **ngay lập tức cho toàn công ty**, không qua duyệt HR. Thiết kế này giữ lại ý tưởng đa địa điểm + tự đăng ký (vì hữu ích) nhưng **vá đúng lỗ hổng đó** bằng bước duyệt bắt buộc trước khi địa điểm mới có hiệu lực.

**Ngoài phạm vi:** không đụng đến bảng `offices` hiện có (mục đích tổ chức/gán nhân viên) — chỉ UNION dữ liệu của nó vào bước tính khoảng cách. Không thêm khái niệm "khách hàng/CRM" (Fuwa AMS không có model này). Không cho phép bán kính riêng theo từng địa điểm (dùng chung `company.gps_radius_meters`).

## 1. Data model

### 1.1. `attendance_records` — thêm cột (migration `0007_remote_checkin_v2.py`)

| Cột | Kiểu | Ghi chú |
|---|---|---|
| `check_out_lat` | `DECIMAL(10,8)` NULL | Đối xứng `check_in_lat` đã có |
| `check_out_lng` | `DECIMAL(11,8)` NULL | Đối xứng `check_in_lng` |
| `check_out_accuracy` | `DECIMAL(8,2)` NULL | Đối xứng `check_in_accuracy` |
| `review_status` | `VARCHAR(20)` NULL | `CHECK (review_status IN ('pending','approved','rejected'))`. NULL cho `type` `onsite`/`manual`. Chỉ áp dụng `type='remote'`. |
| `check_in_photo_url` | `TEXT` NULL | Selfie lúc check-in. Bắt buộc khi `type='remote'`. |
| `check_out_photo_url` | `TEXT` NULL | Selfie lúc check-out. Bắt buộc khi `type='remote'`. |

`review_status` được tính lại ở **cả 2 lần gọi** (check-in và check-out) theo quy tắc: `pending` nếu **bất kỳ lần nào** (vào hoặc ra) ngoài bán kính mọi địa điểm hợp lệ; `approved` chỉ khi **cả 2 lần** đều trong bán kính. Một record đã `approved` ở check-in có thể bị hạ xuống `pending` ở check-out nếu check-out ngoài bán kính — không tự nâng ngược lại `approved` sau khi đã `rejected` (chỉ HR đổi tay qua `PATCH .../review`).

Không thêm `reviewed_by`/`reviewed_at` — hành động Duyệt/Từ chối của HR là 1 UPDATE lên `review_status`, tái dùng cơ chế `audit_logs` đã có (`old_values`/`new_values`/`changed_by`/`changed_at`) thay vì thêm cột trùng mục đích.

### 1.2. Bảng mới `checkin_locations`

| Cột | Kiểu | Ghi chú |
|---|---|---|
| `id` | UUID PK DEFAULT gen_random_uuid() | |
| `name` | `VARCHAR(255)` NOT NULL | |
| `address` | `TEXT` NULL | |
| `latitude` | `DECIMAL(10,8)` NOT NULL | |
| `longitude` | `DECIMAL(11,8)` NOT NULL | |
| `approval_status` | `VARCHAR(20)` NOT NULL DEFAULT `'pending'` | `CHECK IN ('pending','approved','rejected')`. HR tạo tay → `'approved'` ngay. Nhân viên tự đăng ký → `'pending'`. |
| `created_by` | UUID REFERENCES employees(id) ON DELETE SET NULL | NULL nếu HR tạo tay |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT NOW() | |

Không có cột bán kính riêng — dùng chung `company.gps_radius_meters` cho mọi địa điểm (office lẫn `checkin_locations`).

### 1.3. Tập hợp điểm hợp lệ khi tính khoảng cách

```
điểm_hợp_lệ = { o ∈ offices | o.is_active AND o.latitude IS NOT NULL }
            ∪ { l ∈ checkin_locations | l.approval_status = 'approved' }
```

Lấy điểm gần nhất bằng Haversine (hàm `haversine_distance_meters` đã có từ M4), so với `company.gps_radius_meters`. `employee.office_id` **không còn là điều kiện bắt buộc** cho remote check-in (vẫn giữ cho mục đích tổ chức khác).

## 2. Backend API

### 2.1. `POST /api/attendance/remote-checkin` — đổi sang `multipart/form-data`

```
Form fields: latitude, longitude, accuracy (số), photo (file ảnh, bắt buộc)

Response 200:
{ id, action: "check_in"|"check_out", check_in_time, check_out_time,
  distance_meters, matched_location: { name, type: "office"|"checkin_location" } | null,
  review_status: "approved"|"pending" }

Errors:
  403 REMOTE_NOT_ALLOWED   — employee.allow_remote == false (không đổi)
  409 ALREADY_CHECKED_OUT  — không đổi
  400 INVALID_FILE         — ảnh thiếu/sai định dạng/quá size (tái dùng validate_and_save_image)
```

**Bỏ hẳn** `403 LOCATION_TOO_FAR` và `404 OFFICE_NOT_ASSIGNED` — ngoài bán kính giờ vẫn trả `200` với `review_status: "pending"`, `matched_location: null` (không có điểm nào hợp lệ trong bán kính), nhưng `distance_meters` vẫn luôn được tính = khoảng cách tới điểm gần nhất (dù trong hay ngoài bán kính) để hiển thị "cách địa điểm gần nhất Xm".

**Files:**
- Modify: `backend/app/services/attendance_service.py` — `remote_checkin` nhận thêm `photo: UploadFile`, tính tập hợp điểm hợp lệ (offices ∪ checkin_locations approved), lưu `check_out_lat/lng/accuracy`, tính lại `review_status` theo quy tắc mục 1.1
- Modify: `backend/app/api/attendance.py` — route nhận `Form(...)` + `UploadFile`
- Create: `backend/app/models/checkin_location.py`, `backend/app/schemas/checkin_location.py`

### 2.2. `POST /api/attendance/register-location` (EMPLOYEE, cần `allow_remote=true`)

```
Request:  { name, address?, latitude, longitude }
Response 201: { id, name, approval_status: "pending" }
```

### 2.3. Quản lý địa điểm (HR/DIRECTOR) — `backend/app/api/checkin_locations.py`

```
GET   /api/checkin-locations?approval_status=pending   — danh sách
POST  /api/checkin-locations                            — HR tạo tay, approval_status='approved' ngay
PATCH /api/checkin-locations/{id}                        — { approval_status: "approved"|"rejected" }
```

### 2.4. Duyệt bản ghi chấm công remote

```
PATCH /api/attendance/{id}/review — { review_status: "approved"|"rejected" }, role HR/DIRECTOR
```
Ghi `audit_logs` (`table_name='attendance_records'`, `action='UPDATE'`, `old_values`/`new_values` chỉ chứa `review_status`).

### 2.5. Dashboard

`GET /api/dashboard` thêm field `pending_review_count` (đếm `attendance_records.review_status='pending'` của hôm nay).

## 3. Frontend

### 3.1. `RemoteCheckin.jsx`

1. Bấm "Chấm công" → xin GPS (như hiện tại) → xin quyền camera (`getUserMedia`) → hiện video trực tiếp + nút "Chụp ảnh" → chụp vào canvas → xem lại + nút "Chụp lại".
2. Submit: build `FormData` (lat/lng/accuracy + file ảnh) → gọi API multipart mới.
3. Kết quả:
   - `review_status: "approved"` → hiện như hiện tại (giờ vào/ra, trạng thái).
   - `review_status: "pending"` → banner vàng "Đã ghi nhận, ngoài bán kính cho phép. HR sẽ xem xét." + khoảng cách tới điểm gần nhất + nút **"Đăng ký địa điểm này"** → form Tên + Địa chỉ (toạ độ tự điền từ GPS hiện tại) → `POST /api/attendance/register-location` → báo "Đã gửi, chờ HR duyệt".
4. Từ chối quyền camera → thông báo rõ ràng riêng (không phải lỗi API chung chung), chặn hẳn việc gửi check-in nếu thiếu ảnh — không có luồng dự phòng cho thiết bị không có camera.

### 3.2. Trang mới `/checkin-locations` — "Địa điểm chấm công"

Thêm vào `NAV_ITEMS` (`AppShell.jsx`), role-gate HR/DIRECTOR giống `/devices`.
- Bảng: Tên, Địa chỉ, Toạ độ, Trạng thái (badge Chờ duyệt/Đã duyệt/Từ chối), Người đăng ký (rỗng nếu HR tạo tay), nút Duyệt/Từ chối trên dòng `pending`.
- Nút "+ Thêm địa điểm" — HR tạo tay (Tên, Địa chỉ, Toạ độ nhập tay), tạo xong auto `approved`.

### 3.3. `Dashboard.jsx`

Thêm banner thứ 2 (cùng kiểu banner `late_no_checkin` đang có) khi `data.stats.pending_review_count > 0`, bấm vào điều hướng sang `/attendance` đã lọc sẵn `review_status=pending`.

### 3.4. `AttendanceDaily.jsx` / Reports

Thêm cột/badge "Trạng thái duyệt" cho dòng `type='remote'`; modal xem chi tiết bản ghi hiện 2 ảnh selfie (check-in/check-out) nếu có, cùng nút Duyệt/Từ chối cho HR khi `review_status='pending'`.

## 4. Error handling & edge case

- Không có camera/từ chối quyền → chặn ở bước chụp ảnh, không gọi API thiếu ảnh.
- `review_status` tính lại ở cả check-out (mục 1.1) — checkout ngoài bán kính hạ 1 record đã `approved` xuống `pending`.
- Địa điểm tự đăng ký trùng lặp: không chặn ở bước đăng ký — HR tự nhận biết và Từ chối lúc duyệt.
- GUARD/kiosk/manual check-in: không đổi gì, `review_status` luôn NULL, không yêu cầu ảnh.
- `allow_remote=false`: vẫn `403 REMOTE_NOT_ALLOWED` trước khi chạm tới bước GPS/camera.

## 5. Testing

**Backend (pytest, TDD):** Haversine với nhiều điểm (nhiều office + `checkin_locations`); trong bán kính → `approved` tự động, không còn `403`; ngoài bán kính → `pending`; check-out ngoài bán kính hạ `approved` → `pending`; `register-location` tạo đúng `pending` + `created_by`; `PATCH .../review` chỉ HR/DIRECTOR + ghi đúng `audit_logs`; `INVALID_FILE` khi ảnh thiếu/sai định dạng.

**Frontend (Vitest + RTL):** mock `getUserMedia` (cấp quyền/từ chối); mock response `pending` → đúng banner + form đăng ký địa điểm; trang `/checkin-locations` render danh sách + gọi đúng approve/reject.

**Test tay:** phần chụp ảnh thực tế sẽ test sau trên điện thoại thật (PC không có camera) — không block việc viết code/spec.

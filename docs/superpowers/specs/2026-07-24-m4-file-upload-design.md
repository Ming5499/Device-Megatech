# M4 — File Upload (Employee Photo + Company Logo) — Design

**Ngày:** 2026-07-24
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

Đây là sub-project cuối cùng của M4 — hoàn thành `EMP-07` (ảnh đại diện NV) và `SET-03` (logo công ty), đã được ghi nhận từ 2026-07-18 (`docs/decisions.md`) nhưng chưa triển khai. `photo_url`/`logo_url` đã có sẵn trong ERD (`employees`/`companies`), chỉ thiếu API upload.

## Gap: toàn bộ tính năng "Cài đặt" (§8.1/§8.2) chưa từng được xây hoặc gán vào milestone nào

`GET /api/settings` và `PATCH /api/settings` (xem/sửa thông tin công ty) có đầy đủ trong `docs/API_Doc_Fuwa_AMS_v1.0.md` §8.1-8.2 nhưng không có file backend nào (`backend/app/api/settings.py`, `settings_service.py` đều không tồn tại) và không được liệt kê trong bất kỳ milestone nào của `docs/PLAN.md` (M1-M5). Đây là gap thật, không phải cố ý hoãn — có khả năng bị bỏ sót khi lập kế hoạch milestone gốc. Vấn đề: `SET-03` (upload logo) cần 1 trang để chứa nút upload, và trang đó tự nhiên chính là trang Cài đặt.

→ **Decision (đã thống nhất khi brainstorm):** mở rộng scope sub-project này để xây luôn `GET/PATCH /api/settings` + trang Cài đặt frontend, cùng lúc với logo upload — hợp lý hơn nhiều so với xây upload logo cho một trang chưa tồn tại. `EMP-07` không có gap này vì trang Employees đã có sẵn.

*(Ghi lại vào `docs/decisions.md` khi viết implementation plan.)*

**Ngoài scope của spec này:**
- Không có tính năng Settings nào khác ngoài những gì §8.1/§8.2/§8.3 đã đặc tả (không thêm cấu hình mới ngoài các field ERD đã có sẵn trên `companies`).
- Không đổi cơ chế lưu trữ ảnh sang cloud storage (S3...) — Docker volume nội bộ, đúng kiến trúc on-premise của toàn hệ thống.

## 1. Backend — Upload helper dùng chung

**Files:**
- Create: `backend/app/services/upload_service.py` — `validate_and_save_image(file: UploadFile, relative_path: str, output_format: Literal["JPEG", "PNG"]) -> str` (`relative_path` là đường dẫn đầy đủ dưới `uploads/`, VD `"photos/{uuid}.jpg"` hoặc `"logo.png"` — gộp subdir+filename thành 1 tham số, tránh trường hợp rỗng khó xử lý cho logo không có subdir):
  1. Đọc bytes, kiểm tra kích thước ≤ 2MB — quá giới hạn → `AppError(400, "INVALID_FILE", "Chỉ nhận jpg/png, tối đa 2MB")`.
  2. Kiểm tra định dạng thật của file bằng Pillow (`Image.open` + `.verify()`), không tin content-type header (có thể giả mạo) — sai định dạng → cùng lỗi `INVALID_FILE`.
  3. Resize giữ tỷ lệ để vừa khung 400x400 (`Image.thumbnail((400, 400))`, không crop, không phóng to ảnh nhỏ hơn 400x400).
  4. Convert sang `output_format` (`JPEG` cho ảnh NV, `PNG` cho logo — giữ alpha channel cho logo).
  5. Lưu vào `uploads/{relative_path}` (tạo thư mục cha nếu cần), trả về `/uploads/{relative_path}`.
- Modify: `backend/requirements.txt` — thêm `Pillow==10.4.0`.
- Modify: `backend/app/main.py` — mount `StaticFiles(directory="uploads")` tại path `/uploads`; tạo thư mục `uploads/photos/` lúc khởi động (`os.makedirs(..., exist_ok=True)`) nếu chưa có.
- Modify: `docker-compose.yml` — thêm named volume `uploads_data`, mount `uploads_data:/app/uploads` **chỉ vào service `backend`** (worker/scheduler không phục vụ HTTP, không cần).

## 2. Backend — Employee photo (`POST /api/employees/{id}/photo`)

**Files:**
- Modify: `backend/app/schemas/employee.py` — `EmployeeOut` thêm `photo_url: str | None`.
- Modify: `backend/app/services/employee_service.py` — `to_employee_out` thêm `"photo_url": employee.photo_url`; thêm `update_employee_photo(db, employee_id, file: UploadFile) -> str` (gọi `get_employee_or_404`, gọi `upload_service.validate_and_save_image(file, f"photos/{uuid.uuid4()}.jpg", "JPEG")`, set `employee.photo_url`, commit, trả url).
- Modify: `backend/app/api/employees.py` — thêm `POST /{id}/photo` (`require_role("DIRECTOR", "HR")`, khớp API_Doc §5.6), nhận `UploadFile = File(...)` field tên `photo`.

## 3. Backend — Settings (`GET`/`PATCH /api/settings`, `POST /api/settings/logo`)

**Files:**
- Create: `backend/app/schemas/settings.py`:
  ```python
  class SettingsOut(BaseModel):
      company_name: str
      address: str | None
      timezone: str
      gps_radius_meters: int
      default_start_time: str
      default_end_time: str
      default_tolerance_minutes: int
      default_work_days: list[int]
      logo_url: str | None

  class SettingsUpdate(BaseModel):
      company_name: str | None = None
      address: str | None = None
      gps_radius_meters: int | None = None
      default_start_time: str | None = None
      default_end_time: str | None = None
      default_tolerance_minutes: int | None = None
      default_work_days: list[int] | None = None
  ```
  (JSON field `company_name` map tới cột DB `companies.name` — tên khác nhau có chủ đích theo đúng API_Doc, cần map tường minh trong service, không dùng `model_dump()` trực tiếp lên object.)
- Create: `backend/app/services/settings_service.py`:
  - `get_settings(db) -> dict` — company là dòng duy nhất (`select(Company).limit(1)).scalar_one()`, đúng pattern đã dùng ở `remote_checkin`.
  - `update_settings(db, data: SettingsUpdate) -> None` — chỉ set field có trong `data.model_dump(exclude_unset=True)`, map `company_name`→`name` tường minh.
  - `update_company_logo(db, file: UploadFile) -> str` — gọi `upload_service.validate_and_save_image(file, "logo.png", "PNG")` (tên cố định, mỗi lần upload mới ghi đè — công ty chỉ có 1 logo), set `company.logo_url`, commit, trả url.
- Create: `backend/app/api/settings.py`: `GET /api/settings` (`require_role("DIRECTOR", "HR")`), `PATCH /api/settings` (`require_role("DIRECTOR")`), `POST /api/settings/logo` (`require_role("DIRECTOR")`, field `logo`).
- Modify: `backend/app/main.py` — đăng ký `settings_router`.

## 4. Frontend — Trang Cài đặt (`/settings`)

**Files:**
- Create: `frontend/src/api/settings.js` — `getSettings()`, `updateSettings(payload)`, `uploadCompanyLogo(file)` (dùng `FormData`, field `logo`).
- Create: `frontend/src/pages/Settings.jsx` — form load `getSettings()`, sửa từng field, `PATCH` chỉ gửi field đã đổi (so sánh với giá trị gốc trước khi submit). Khung upload logo + preview ảnh hiện tại, nút upload chỉ hiện khi `currentRole === 'DIRECTOR'` (cùng pattern đã dùng ở Devices/Reports) — HR chỉ xem, không sửa được (kể cả field khác, không riêng logo, đúng API_Doc PATCH "Chỉ DIRECTOR").
- Modify: `frontend/src/router.jsx` — thêm route `/settings` (trong `AppShell`).
- Modify: `frontend/src/components/layout/AppShell.jsx` — thêm mục "Cài đặt" vào sidebar.

## 5. Frontend — Employee photo (Employees page)

**Files:**
- Modify: `frontend/src/api/employees.js` — thêm `uploadEmployeePhoto(id, file)`.
- Modify: `frontend/src/pages/Employees.jsx` — thêm ô upload ảnh trong modal **sửa** NV đã có (không phải modal tạo mới — cần `{id}` tồn tại trước); hiện thumbnail nhỏ (`photo_url`) trong cột đầu bảng danh sách nếu có, else giữ nguyên hiển thị hiện tại.

## 6. Testing

Backend: pytest thật — dùng Pillow tạo ảnh hợp lệ trong bộ nhớ (`io.BytesIO`) cho test, không cần file cố định trên đĩa. Test: resize thực sự chạy (đọc lại file đã lưu, xác nhận `width/height ≤ 400`); reject file > 2MB; reject sai định dạng (upload 1 file text giả dạng .jpg → `INVALID_FILE`); role-gate đúng cho cả 3 route (`photo`: DIRECTOR/HR; `logo`+`PATCH settings`: DIRECTOR only; `GET settings`: DIRECTOR/HR); `PATCH /api/settings` chỉ đổi field gửi lên, field khác giữ nguyên (partial update); map đúng `company_name`↔`name`. Frontend: Vitest + RTL — Settings form load/hiển thị đúng, submit chỉ gửi field đã đổi, ẩn nút sửa/upload với role HR; Employees modal sửa gọi đúng `uploadEmployeePhoto`.

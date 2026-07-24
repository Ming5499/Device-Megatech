# Import Excel hàng loạt nhân viên (EMP-09) — Design

**Ngày:** 2026-07-24
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

Sub-project cuối trong loạt gap P1/P2 rà lại từ PRD §4.5. EMP-09 ("Import Excel — Upload file .xlsx để thêm nhiều nhân viên cùng lúc") chưa từng được đặc tả ở bất kỳ đâu (không có trong ERD, API_Doc, hay design handoff mockup) — PRD chính nó ghi rõ lý do hoãn: "Manual nhập ổn với < 100 NV". Vì vậy toàn bộ thiết kế dưới đây là quyết định mới, không phải hiện thực hoá tài liệu có sẵn.

**2 quyết định sản phẩm đã chốt lúc brainstorm:**
- **Xử lý lỗi từng dòng:** best-effort — import các dòng hợp lệ, báo lỗi rõ theo số dòng cho các dòng sai, thay vì all-or-nothing.
- **Mật khẩu:** tự sinh qua `_generate_temp_password()` đã có (giống reset-password) — không đọc mật khẩu từ file Excel, tránh rủi ro bảo mật.

**Ngoài scope của spec này:**
- Không có tính năng "tải template mẫu" (download .xlsx mẫu) — chỉ ghi rõ tên cột cần thiết trong UI.
- Không gửi email tự động cho từng NV mới tạo qua import (dù `email_client` đã có từ sub-project SMTP trước) — HR tự lấy danh sách email/mật khẩu tạm từ response rồi gửi thủ công. Có thể làm sau nếu cần.
- RPT-06, GPS-05 — sub-project riêng, brainstorm sau nếu cần.

## 1. Backend — `POST /api/employees/import`

**Files:**
- Create: `backend/app/services/employee_import_service.py`
- Modify: `backend/app/api/employees.py`
- Modify: `backend/requirements.txt` — không cần, `openpyxl==3.1.2` đã có sẵn (dùng cho `report_export_service.py`).
- Test: `backend/tests/test_employee_import.py`

**Interfaces:**
- Produces: `employee_import_service.import_employees_from_excel(db: AsyncSession, file: UploadFile, caller_role: str) -> dict` — trả `{"created": [...], "errors": [...]}`.
- Route: `POST /api/employees/import`, `require_role("DIRECTOR", "HR")` (giống `POST /api/employees`), multipart file field `file`.

**Cột Excel** (hàng đầu tiên = header, so khớp không phân biệt hoa/thường + khoảng trắng thừa), khớp đúng tên field trong form tạo NV đơn lẻ hiện có (`Employees.jsx`):

| Cột | Field | Bắt buộc | Ghi chú |
|---|---|---|---|
| Họ tên | `full_name` | Có | |
| Email | `email` | Có | |
| Vai trò | `role` | Không | Mặc định `EMPLOYEE` nếu để trống. Giá trị hợp lệ: `EMPLOYEE`/`HR`/`GUARD`/`DIRECTOR`. |
| Chức danh | `job_title` | Không | |
| Phòng ban | `department_id` | Không | Ghi **tên** phòng ban, resolve sang ID qua tra cứu (không phân biệt hoa/thường). Tên không tồn tại → lỗi dòng đó. |
| Ca làm | `shift_id` | Không | Giống Phòng ban, resolve theo tên ca. |
| Cơ sở | `office_id` | Không | Giống Phòng ban, resolve theo tên cơ sở. |
| Mã nhân viên (Device ID) | `device_user_id` | Không | |
| Cho phép remote | `allow_remote` | Không | `"Có"`/`"TRUE"`/`"1"` → `true`, còn lại → `false`. |

**Xử lý:**
- File không mở được bằng `openpyxl.load_workbook` (không phải .xlsx hợp lệ) → `AppError(400, "INVALID_FILE", "File không hợp lệ, chỉ nhận .xlsx")`.
- Số dòng dữ liệu (trừ header) > 500 → `AppError(400, "TOO_MANY_ROWS", "Tối đa 500 dòng mỗi lần import")`.
- Header không khớp danh sách cột mong đợi → `AppError(400, "INVALID_TEMPLATE", "Cột không đúng định dạng, xem hướng dẫn")`.
- Tra cứu toàn bộ `departments`/`shifts`/`offices` một lần trước khi lặp qua các dòng (không query lại mỗi dòng), build map tên (đã chuẩn hoá thường + trim) → ID.
- Với mỗi dòng: resolve tên phòng ban/ca/cơ sở sang ID (tên không khớp → thêm vào `errors`, bỏ qua dòng, không gọi `create_employee`); sinh mật khẩu tạm; gọi `employee_service.create_employee(db, EmployeeCreate(...), caller_role)` — tái dùng nguyên validate/check trùng email/device_id/HR-không-tạo-được-DIRECTOR đã có. Bắt `AppError` từ `create_employee`, thêm vào `errors` kèm số dòng + message gốc, tiếp tục dòng kế tiếp (mỗi dòng tự `commit()` độc lập bên trong `create_employee`, nên lỗi 1 dòng không rollback dòng khác).
- Dòng thành công → thêm vào `created`: `{"row": N, "employee_id": str, "email": str, "temp_password": str}`.
- Dòng lỗi → thêm vào `errors`: `{"row": N, "message": str}`.
- Response luôn `200 OK` (kể cả khi `errors` không rỗng) — bản thân request đã xử lý xong, không phải lỗi hệ thống.

## 2. Frontend — `Employees.jsx`

**Files:**
- Modify: `frontend/src/api/employees.js` — thêm `importEmployees(file)`.
- Modify: `frontend/src/pages/Employees.jsx`.
- Test: `frontend/src/pages/Employees.test.jsx`.

Nút "Import Excel" đặt cạnh "+ Thêm nhân viên" — mở file picker ẩn (giống pattern `handlePhotoUpload` đã có), chọn file → gọi `importEmployees(file)` → refetch danh sách nhân viên → hiện modal kết quả: số dòng tạo thành công, và danh sách lỗi theo số dòng (nếu có). Text hướng dẫn ngắn cạnh nút, liệt kê đúng 9 tên cột mong đợi theo đúng thứ tự.

## 3. Testing

**Backend:**
- File hợp lệ, toàn bộ dòng đúng → tất cả tạo thành công, `errors` rỗng.
- File có dòng email trùng (với DB hoặc trùng trong chính file) → dòng đó vào `errors` với message rõ, các dòng khác vẫn tạo.
- File có dòng ghi tên phòng ban không tồn tại → dòng đó lỗi, không gọi `create_employee`.
- HR upload file có dòng `Vai trò = DIRECTOR` → dòng đó lỗi `FORBIDDEN` (tái dùng đúng check có sẵn), các dòng khác vẫn tạo.
- File không phải .xlsx (ví dụ nội dung text thường) → `400 INVALID_FILE`.
- File > 500 dòng → `400 TOO_MANY_ROWS`, không tạo dòng nào.
- Header sai cột → `400 INVALID_TEMPLATE`.
- Role EMPLOYEE/GUARD gọi endpoint → `403` (giống mọi route tạo NV khác).

**Frontend:**
- Chọn file → gọi đúng `importEmployees(file)`, sau đó `refetch()` danh sách.
- Hiện đúng số dòng thành công + danh sách lỗi từ response.

# Nghỉ phép (Time Off) — Design

**Ngày:** 2026-07-28
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

`docs/PRD_Fuwa_AMS_v1.0.md` mục 7 (Ngoài phạm vi Phase 1) liệt kê rõ "Quản lý đơn nghỉ phép — Cần workflow phức tạp, phase 2". Đây là sub-project đầu tiên triển khai mục đó, theo đúng cách các mục Phase 2 khác đã được làm dần (DEV-09, Remote Check-in v2...).

Thiết kế dựa trên 2 nguồn tham khảo:
1. Ảnh chụp UI module Time Off của Odoo (`docs/time off/*.png`) + tài liệu Odoo 19 chính thức (leave types, accrual plans, allocations, approval workflow).
2. Bản mockup HTML tương tác do người dùng tự thiết kế riêng cho Fuwa AMS (`docs/design_handoff_cham_cong/Cham Cong Fuwa.dc.html`, mục "Nghỉ phép") — đây là nguồn sự thật chính cho UI, đã xem trực tiếp trong trình duyệt để đối chiếu pixel-level.

**Đơn giản hoá có chủ đích so với Odoo** (đã thống nhất khi brainstorm):
- Không có **Accrual Plan** (tích lũy tự động theo tháng/thâm niên) — chỉ cấp tay (allocation thủ công).
- Không có **duyệt 2 cấp** (manager → HR) — chỉ HR/Director duyệt, khớp pattern mọi nơi khác trong Fuwa AMS.
- Không có khái niệm **"Ngày bắt buộc"** riêng — chỉ có Ngày lễ (company-wide, không trừ phép).
- Không tích hợp payroll (ngoài phạm vi Fuwa AMS theo PRD).

## 1. Data model

### 1.1. Bảng mới `leave_types`

| Cột | Kiểu | Ghi chú |
|---|---|---|
| `id` | UUID PK | |
| `name` | VARCHAR(255) NOT NULL | VD: Nghỉ phép năm, Nghỉ ốm, Nghỉ không lương |
| `color` | VARCHAR(20) NOT NULL | Mã màu hex, dùng cho badge/chấm màu trên lịch/báo cáo tổng quan |
| `requires_allocation` | BOOLEAN NOT NULL DEFAULT true | `true`: phải có đủ số dư `leave_allocations` mới gửi được đơn (VD Nghỉ phép năm). `false`: không kiểm tra số dư, luôn cho gửi (VD Nghỉ ốm, Nghỉ không lương) |
| `is_active` | BOOLEAN NOT NULL DEFAULT true | Soft delete, không xoá cứng (đúng convention Fuwa AMS) |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT NOW() | |

### 1.2. Bảng mới `leave_allocations`

| Cột | Kiểu | Ghi chú |
|---|---|---|
| `id` | UUID PK | |
| `employee_id` | UUID NOT NULL REFERENCES employees(id) ON DELETE CASCADE | |
| `leave_type_id` | UUID NOT NULL REFERENCES leave_types(id) ON DELETE RESTRICT | |
| `days_granted` | DECIMAL(5,1) NOT NULL CHECK (days_granted > 0) | Hỗ trợ `.5` (nửa ngày) |
| `valid_from` | DATE NOT NULL | |
| `valid_to` | DATE NOT NULL | |
| `note` | TEXT | |
| `created_by` | UUID REFERENCES employees(id) ON DELETE SET NULL | HR/Director đã cấp |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT NOW() | |

`CONSTRAINT chk_leave_allocations_dates CHECK (valid_to >= valid_from)`.

### 1.3. Bảng mới `leave_requests`

| Cột | Kiểu | Ghi chú |
|---|---|---|
| `id` | UUID PK | |
| `employee_id` | UUID NOT NULL REFERENCES employees(id) ON DELETE CASCADE | |
| `leave_type_id` | UUID NOT NULL REFERENCES leave_types(id) ON DELETE RESTRICT | |
| `date_from` | DATE NOT NULL | |
| `date_to` | DATE NOT NULL | |
| `half_day` | VARCHAR(10) | NULL / `'morning'` / `'afternoon'`. Chỉ có giá trị khi `date_from = date_to` |
| `days_count` | DECIMAL(5,1) NOT NULL | Tự tính: `(date_to - date_from + 1)`, hoặc `0.5` nếu `half_day` khác NULL |
| `reason` | TEXT | |
| `status` | VARCHAR(20) NOT NULL DEFAULT 'pending' | `pending` / `approved` / `rejected` |
| `reviewed_by` | UUID REFERENCES employees(id) ON DELETE SET NULL | |
| `reviewed_at` | TIMESTAMPTZ | |
| `created_by` | UUID NOT NULL REFERENCES employees(id) ON DELETE RESTRICT | Ai tạo đơn — HR/Director có thể tạo hộ NV khác, khác `employee_id` trong trường hợp đó |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT NOW() | |

Ràng buộc nghiệp vụ (kiểm tra ở service, không phải CHECK constraint vì cần join):
- `date_to >= date_from`.
- `half_day IS NOT NULL` chỉ hợp lệ khi `date_from = date_to`.
- Không cho tạo đơn chồng lấn ngày với đơn `pending`/`approved` khác của cùng `employee_id` (kể cả nửa ngày trùng buổi).
- Nếu `leave_types.requires_allocation = true`: tổng `days_count` của các đơn `approved`/`pending` cùng loại, cùng nhân viên, phải không vượt quá tổng `days_granted` còn hiệu lực (`valid_from <= hôm nay <= valid_to`) của loại đó.

### 1.4. Bảng mới `holidays`

| Cột | Kiểu | Ghi chú |
|---|---|---|
| `id` | UUID PK | |
| `name` | VARCHAR(255) NOT NULL | |
| `date_from` | DATE NOT NULL | |
| `date_to` | DATE NOT NULL | Bằng `date_from` nếu chỉ 1 ngày |
| `created_at` | TIMESTAMPTZ NOT NULL DEFAULT NOW() | |

`CONSTRAINT chk_holidays_dates CHECK (date_to >= date_from)`. Áp dụng cho toàn công ty, không phân biệt cơ sở/lịch làm việc riêng.

## 2. Luồng nghiệp vụ

1. **Gửi đơn**: nhân viên (hoặc HR/Director thay mặt) chọn loại nghỉ, khoảng ngày (hoặc 1 ngày + nửa ngày sáng/chiều), lý do → tạo `leave_requests` status=`pending`. Validate theo mục 1.3.
2. **Duyệt**: HR/Director vào tab "Quản lý" → "Xác thực" hoặc "Từ chối". Cập nhật `status`, `reviewed_by`, `reviewed_at`.
3. **Không có luồng sửa/huỷ đơn đã duyệt** qua tay nhân viên — giữ đơn giản cho bản đầu.
4. **Cấp phép**: HR/Director vào tab "Phân bổ ngày nghỉ" → "+ Cấp ngày nghỉ" → chọn 1 hoặc nhiều nhân viên (hoặc cả phòng ban) + loại nghỉ + số ngày + hiệu lực → tạo N bản ghi `leave_allocations` (1 bản ghi/nhân viên).

## 3. Tích hợp với chấm công hiện có

**Không đổi `attendance_records`/`attendance_records.status`** — nghỉ phép và ngày lễ được tính ở tầng đọc, giống cách "Vắng" hiện tại được tự suy luận khi không có bản ghi (không phải lúc nào cũng lưu DB):

- `_attendance_rows_for_date` / `get_calendar` (`backend/app/services/attendance_service.py`): với mỗi (nhân viên, ngày) chưa có `attendance_record` thật, trước khi mặc định gán `"absent"` → kiểm tra theo thứ tự:
  1. Ngày nằm trong `holidays` (bất kỳ `date_from..date_to` nào phủ ngày đó)? → trả `status: "holiday"`.
  2. Có `leave_requests` status=`approved` phủ ngày đó (không phân biệt nửa ngày, cả ngày coi là nghỉ)? → trả `status: "on_leave"`.
  3. Ngược lại → giữ nguyên logic cũ (`"absent"` nếu là ngày làm việc theo ca).
- **`finalize_daily_attendance` job** (đóng ngày lúc 23:59): trước khi tạo bản ghi `status='absent'`, áp dụng đúng 2 điều kiện loại trừ trên — có thì bỏ qua, không tạo bản ghi Vắng.
- Dashboard (`_compute_dashboard_summary`): các phép đếm dựa trên `records`/ngày làm việc cần loại trừ nhân viên đang `on_leave`/`holiday` khỏi diện "vắng" tương tự.

## 4. Giao diện

Thêm mục nav mới **"Nghỉ phép"** (route `/leave`) trong `AppShell.jsx`, dùng `PillTabs` như trang Báo cáo/Organization, 5 tab khớp đúng mockup `Cham Cong Fuwa.dc.html`:

### 4.1. "Đơn của tôi"
Bảng đơn của nhân viên hiện tại (Loại ngày nghỉ, Ngày bắt đầu, Ngày kết thúc, Tổng thời gian, Trạng thái). Nút **"+ Tạo đơn nghỉ phép"** mở modal: **Nhân viên** (select — HR/Director chọn được bất kỳ ai, EMPLOYEE bị khoá cứng = chính mình), **Loại ngày nghỉ** (select), **Ngày bắt đầu/Ngày kết thúc**, và khi 2 ngày bằng nhau thì hiện thêm **select "Cả ngày / Sáng / Chiều"**, **Lý do** (textarea).

### 4.2. "Quản lý" (chỉ HR/Director thấy tab này)
Bộ lọc Trạng thái + Phòng ban. Bảng: Nhân viên, Phòng ban, Loại ngày nghỉ, Bắt đầu, Kết thúc, Trạng thái, Thao tác (nút **"Xác thực"** / **"Từ chối"** — chỉ hiện khi `status='pending'`).

### 4.3. "Báo cáo tổng quan"
Lịch cả năm dạng mini-calendar theo tháng (12 khối), mỗi ngày có đơn nghỉ được tô màu theo trạng thái: `Đã phê duyệt` (xanh dương nhạt), `Cần phê duyệt` (vàng), `Bị từ chối` (đỏ nhạt). Legend ở trên.

### 4.4. "Phân bổ ngày nghỉ" (chỉ HR/Director thấy tab này)
Bảng: Nhân viên, Loại ngày nghỉ, Đã phân bổ, Đã dùng, Còn lại (tính từ `leave_allocations` trừ tổng `days_count` các đơn `approved`). Nút **"+ Cấp ngày nghỉ"** (mở form: chọn 1 hoặc nhiều nhân viên/theo phòng ban, loại nghỉ, số ngày, hiệu lực từ-đến) và nút **"Xuất Excel"** (tái dùng `report_export_service.py` pattern) — gộp luôn vai trò báo cáo số dư, không tách trang Báo cáo riêng.

### 4.5. "Cấu hình" (chỉ HR/Director thấy tab này)
2 sub-tab:
- **"Loại ngày nghỉ"**: form tạo (Tên, Màu, checkbox "Yêu cầu phân bổ trước") + bảng danh sách (Tên, Yêu cầu phân bổ: Có/Không, Sửa/Xoá — xoá = `is_active=false`).
- **"Ngày lễ"**: form tạo (Tên, Ngày bắt đầu, Ngày kết thúc) + bảng danh sách (Sửa/Xoá).

## 5. Phân quyền

| Hành động | Vai trò |
|---|---|
| Xem/gửi đơn của chính mình | Mọi vai trò (EMPLOYEE, GUARD, HR, DIRECTOR) |
| Tạo đơn hộ người khác | HR, DIRECTOR |
| Xem tab "Quản lý", Xác thực/Từ chối | HR, DIRECTOR |
| Xem tab "Phân bổ ngày nghỉ", cấp phép | HR, DIRECTOR |
| Xem tab "Báo cáo tổng quan" | HR, DIRECTOR |
| Cấu hình loại nghỉ / ngày lễ | HR, DIRECTOR |

Khớp đúng RBAC hiện có của Fuwa AMS (không có khái niệm "trưởng phòng duyệt" — chỉ 2 tầng HR/Director như driver mọi nơi khác).

## 6. Testing

Backend: pytest — test tính `days_count` (ngày trọn/nửa ngày), test chặn chồng lấn ngày, test chặn vượt số dư khi `requires_allocation=true`, test không chặn khi `requires_allocation=false`, test luồng gửi→duyệt→từ chối, test `_attendance_rows_for_date`/`finalize_daily_attendance` trả đúng `on_leave`/`holiday` thay vì `absent`, test phân quyền từng route.
Frontend: Vitest + RTL cho từng tab, mock API tương ứng.

## 7. Chia sub-project để lên plan/code

1. **Nghỉ phép — Core**: `leave_types`/`leave_allocations`/`leave_requests`/`holidays`, luồng gửi-duyệt, tích hợp chấm công (mục 3), giao diện đầy đủ 5 tab (mục 4), phân quyền (mục 5).
2. *(Không cần sub-project báo cáo riêng — đã gộp Xuất Excel vào tab "Phân bổ ngày nghỉ" của sub-project 1.)*

Do đã gộp báo cáo vào Core, toàn bộ thiết kế này gói gọn trong **1 sub-project duy nhất** thay vì 2 như dự kiến ban đầu.

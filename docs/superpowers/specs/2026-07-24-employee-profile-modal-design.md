# Modal profile nhân viên (EMP-08) — Design

**Ngày:** 2026-07-24
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

Tiếp tục loạt gap P1/P2 sau khi hoàn thành Dashboard late-no-checkin alert. PRD §4.5 EMP-08: "Profile page — Click vào tên xem mini calendar cá nhân + thống kê tháng." Rà code thật phát hiện cả 2 endpoint cần thiết đã tồn tại sẵn và đều đã hỗ trợ `emp_id`:
- `GET /api/attendance/calendar?month&year&emp_id=` (`attendance_service.get_calendar`) — trả `{month, year, working_days, employees: [{id, full_name, department, shift, calendar: {"YYYY-MM-DD": {id, status}}}]}`.
- `GET /api/reports/monthly?month&year&emp_id=` (`report_service.get_monthly_report`) — trả `{period, records: [{employee, department, shift, on_time, late, absent, incomplete, total_working_days}]}`.

Vì vậy sub-project này **không cần thay đổi backend** — thuần frontend, ghép 2 API đã có vào một modal mới.

**Ngoài scope của spec này:**
- Không cho sửa chấm công từ modal profile (chỉ xem) — tránh modal lồng modal, đúng chữ "xem" trong PRD.
- Không tách modal thành component file riêng — khớp đúng convention hiện có của toàn bộ frontend (mọi trang tự chứa modal của nó trong cùng file: `Kiosk.jsx`, `Calendar.jsx`, `Settings.jsx`, `Employees.jsx` đều vậy).
- RPT-06, GPS-05, EMP-09 — sub-project riêng, brainstorm sau.

## 1. Frontend — `Employees.jsx`

**Files:**
- Modify: `frontend/src/pages/Employees.jsx`
- Test: `frontend/src/pages/Employees.test.jsx`

**Interfaces:**
- Consumes: `getCalendar(month, year, filters)` (`frontend/src/api/attendance.js`, đã có), `getMonthlyReport(params)` (`frontend/src/api/reports.js`, đã có).

**Thay đổi:**
- Cột "Họ tên" trong `Table` (hiện `render: (e) => <span className="font-semibold">{e.full_name}</span>`, không có `onClick`) — thêm `onClick={() => openProfile(e)}` cùng style cursor-pointer, mở modal profile mới.
- State mới: `profileEmp` (employee object | null — điều khiển mở/đóng modal), `profileMonth`/`profileYear` (mặc định tháng/năm hiện tại, reset lại mỗi lần mở modal cho một nhân viên), `profileCalendar`/`profileReport` (dữ liệu fetch được), `profileLoading`.
- `openProfile(emp)`: set `profileEmp = emp`, reset `profileMonth`/`profileYear` về tháng hiện tại, trigger fetch.
- Fetch effect: khi `profileEmp`/`profileMonth`/`profileYear` đổi (và `profileEmp` không null) → gọi song song `getCalendar(profileMonth, profileYear, {emp_id: profileEmp.id})` và `getMonthlyReport({month: profileMonth, year: profileYear, emp_id: profileEmp.id})`, lưu kết quả.
- Modal mới (`Modal` component đã có), tiêu đề = tên nhân viên, nội dung:
  - Điều hướng tháng: 2 nút ‹ › đổi `profileMonth`/`profileYear` — logic y hệt `Calendar.jsx`'s `shiftMonth` (xử lý tràn tháng 1↔12 giữa các năm).
  - Mini calendar: 1 dải ô ngang, mỗi ô = 1 ngày trong tháng, dùng `STATUS_META[cell.status]` để tô màu/mã — kỹ thuật render giống hệt `Calendar.jsx`'s day-cell loop, nhưng chỉ với `profileCalendar.employees[0]?.calendar` (không phải nhiều hàng nhân viên). Nếu `profileCalendar.employees` rỗng (nhân viên chưa có bản ghi chấm công nào tháng đó — xác nhận từ code: cả `get_calendar` và `get_monthly_report` chỉ trả record đã tồn tại thật, không tự sinh "vắng" cho ô trống) → hiện text "Chưa có dữ liệu chấm công tháng này" thay vì dải ô rỗng.
  - Thống kê tháng: đọc `profileReport.records[0]` — hiện `on_time`/`late`/`absent`/`incomplete`/`total_working_days` dạng nhãn/số đơn giản. Nếu `profileReport.records` rỗng (nhân viên chưa được gán ca — `_scoped_employees` lọc `shift_id.is_not(None)`) → hiện text tương tự, không crash trên `records[0]` undefined.
- `closeProfile()`: reset toàn bộ state profile về null/mặc định.

## 2. Testing

**Frontend** (`Employees.test.jsx`):
- Click tên nhân viên → modal mở, tiêu đề đúng tên NV, gọi đúng `getCalendar`/`getMonthlyReport` với `emp_id` đúng và tháng/năm hiện tại.
- Calendar + thống kê render đúng giá trị từ mock response.
- Chuyển tháng (nút ‹ ›) → gọi lại 2 API với tháng/năm mới.
- `profileCalendar.employees` rỗng → hiện fallback text, không crash.
- `profileReport.records` rỗng → hiện fallback text, không crash.

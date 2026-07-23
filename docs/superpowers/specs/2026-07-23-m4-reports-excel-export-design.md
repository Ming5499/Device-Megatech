# M4 — Reports + Excel Export — Design

**Ngày:** 2026-07-23
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

M4's sub-project đầu tiên (GPS remote check-in + `finalize_daily_attendance`) đã hoàn thành và merge vào `master`. Đây là sub-project thứ 2 của M4: trang Báo cáo cho DIRECTOR/HR — tổng hợp chấm công theo kỳ, xuất Excel, không cần bảng mới (thuần tính toán từ `attendance_records`/`shifts`/`employees`/`departments` đã có).

**Ngoài scope của spec này:**
- Kiosk, file upload photo/logo — sub-project M4 khác.
- Xuất PDF — design handoff (`Admin_Web.dc.html`) có nút "Xuất PDF" nhưng không có API/thư viện nào được chỉ định trong SAD/API_Doc — không build UI chết, giống cách đã bỏ Kiosk tabs/`is_default` checkbox ở M3-frontend.
- EMPLOYEE self-service — không liên quan, trang Báo cáo chỉ DIRECTOR/HR.

## 1. Backend — `GET /api/reports/monthly` + `GET /api/reports/monthly/export`

Contract JSON đã có sẵn trong `docs/API_Doc_Fuwa_AMS_v1.0.md` §7.1-7.2 — dùng làm nguồn sự thật cho request/response shape của endpoint tổng hợp:

```
GET /api/reports/monthly
  Params: (month + year) HOẶC (start_date + end_date) — đúng 1 cặp, không cả 2/thiếu cả 2 → 400 INVALID_PERIOD
          dept_id?, emp_id?
  Response 200: { period, records: [{ employee, department, shift, on_time, late, absent, incomplete, total_working_days }] }
  Auth: DIRECTOR, HR. Cache 300s (Redis, key gồm đủ params).

GET /api/reports/monthly/export
  Params: giống trên (không cache)
  Response: file .xlsx (Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,
             Content-Disposition: attachment; filename="cham_cong_<start>_<end>.xlsx")
  Auth: DIRECTOR, HR.

GET /api/reports/overtime   (endpoint mới, không có trong API_Doc — xem Gap §2)
  Params: giống /monthly (không cache — RPT-05 là P2, chưa cần polling/cache)
  Response 200: { period, records: [{ employee, department, shift, days, hours }] }
  Auth: DIRECTOR, HR.
```

**Files:**
- Create: `backend/app/services/report_service.py` — `resolve_period(month, year, start_date, end_date) -> tuple[date, date]`, `get_monthly_report(db, start_date, end_date, dept_id=None, emp_id=None) -> dict`, `get_overtime_report(db, start_date, end_date, dept_id=None, emp_id=None) -> dict`
- Create: `backend/app/services/report_export_service.py` — `build_monthly_report_xlsx(report: dict) -> BytesIO` (dùng `openpyxl`)
- Create: `backend/app/api/reports.py` — router `GET /monthly`, `GET /monthly/export`
- Modify: `backend/app/main.py` — `app.include_router(reports_router)`
- Modify: `backend/requirements.txt` — thêm `openpyxl` (đã ghi trong SAD §..., chưa có trong file)

**Logic `resolve_period`:**
1. Đúng 1 trong 2 cặp `(month, year)` / `(start_date, end_date)` được truyền — sai (thiếu cả 2, thừa cả 2, hoặc thiếu 1 nửa của 1 cặp) → `AppError(400, "INVALID_PERIOD", ...)`.
2. `month+year` → `start_date` = ngày 1 tháng đó, `end_date` = ngày cuối tháng đó (dùng `calendar.monthrange`).
3. `start_date > end_date` → `AppError(400, "INVALID_PERIOD", ...)`.

**Logic `get_monthly_report`** (query-rồi-aggregate-trong-Python, giống `dashboard_service._compute_dashboard_summary`):
1. Lấy employees `is_active=True` + có `shift_id` (khớp quy ước Dashboard/AttendanceDaily/Calendar — không mở rộng NV đã nghỉ), filter thêm `department_id`/`id` nếu có `dept_id`/`emp_id`.
2. Lấy toàn bộ `attendance_records` của các NV đó trong khoảng `[start_date, end_date]`.
3. Với mỗi NV: đếm `status` (`on_time`/`late`/`absent`/`incomplete`) từ các record của họ trong kỳ; `total_working_days` = số ngày trong `[start_date, end_date]` mà `isoweekday() ∈ shift.working_days` (ca hiện tại của NV — báo cáo là 1 dòng/NV, không gắn nhiều ca lịch sử như Calendar/Daily).
4. `department`/`shift` hiển thị = tên phòng ban/ca *hiện tại* của NV.

**Logic `get_overtime_report`** (gap không có trong PRD/API_Doc/ERD — xem quyết định bên dưới):
1. Cùng phạm vi NV + kỳ như trên.
2. Với mỗi `attendance_record` trong kỳ có đủ `check_in_time` VÀ `check_out_time` (tức `status ∈ {on_time, late}`): lấy `shift` theo `record.shift_id` (snapshot, không phải ca hiện tại — khớp decision 2026-07-22 về snapshot ca theo record).
   - Nếu ngày của record thuộc `shift.working_days`: `OT_giờ = max(0, (check_out_time − check_in_time) − giờ_ca_chuẩn)`, giờ_ca_chuẩn = `end_time − start_time` (cộng 24h nếu `is_overnight` và `end < start`).
   - Nếu KHÔNG thuộc `shift.working_days` (làm ngày nghỉ): `OT_giờ` = toàn bộ `check_out_time − check_in_time`.
3. Tổng theo NV: `days` = số record có `OT_giờ > 0`, `hours` = tổng `OT_giờ`.

**Excel export** (`build_monthly_report_xlsx`): 1 sheet, header row (Họ tên/Phòng ban/Ca/Đúng giờ/Muộn/Vắng/Chưa hoàn tất/Tổng công — khớp cột trong design handoff + RPT-01), 1 row/NV từ `get_monthly_report`'s `records`. Trả `BytesIO`, route wrap bằng `StreamingResponse` với 2 header đúng API_Doc §7.2.

## 2. Gap: Overtime (RPT-05) — công thức và endpoint

**Gap 1 — công thức:** RPT-05 ("Tổng giờ làm thêm so với ca tiêu chuẩn") không có công thức trong PRD/API_Doc/ERD.

**Decision** (đã thống nhất khi brainstorm): `OT = max(0, giờ_thực_tế − giờ_ca_chuẩn)` cho ngày làm việc bình thường; ngày KHÔNG thuộc `working_days` của ca thì toàn bộ giờ thực tế tính là OT (không có "giờ chuẩn" để so sánh — làm ngày nghỉ = toàn bộ là giờ thêm). Chỉ tính trên record có đủ check-in + check-out (record `incomplete`/`absent` không đóng góp OT).

**Gap 2 — endpoint:** API_Doc chỉ đặc tả §7.1/§7.2 (Tổng hợp + Export) — không có endpoint nào cho RPT-05 (P2, không nằm trong đặc tả gốc), nhưng design handoff (`Admin_Web.dc.html`) có sẵn tab Overtime nên user chọn build cùng đợt này thay vì hoãn.

**Decision:** thêm endpoint mới `GET /api/reports/overtime` (không có trong API_Doc gốc), cùng auth/param convention với `/monthly`, không cache (P2, không phải đường polling nóng).

*(Ghi lại đầy đủ cả 2 gap vào `docs/decisions.md` cùng lúc viết implementation plan, theo đúng quy trình CLAUDE.md.)*

## 3. Frontend — trang Báo cáo (`/reports`)

**Files:**
- Create: `frontend/src/api/reports.js` — `getMonthlyReport(params)`, `getOvertimeReport(params)`, `exportMonthlyReport(params)` (axios `responseType: 'blob'`, đọc `Content-Disposition` lấy filename, tạo `<a download>` tạm)
- Create: `frontend/src/pages/Reports.jsx`
- Modify: `frontend/src/router.jsx` — thêm route `/reports` (trong `AppShell`, cùng nhóm DIRECTOR/HR như Employees/Organization/Devices)
- Modify: `frontend/src/components/layout/AppShell.jsx` — thêm mục "Báo cáo" vào sidebar

**Layout:** header "Báo cáo" + nút "Xuất Excel" (nút "Xuất PDF" của design handoff bị bỏ — không có API). `PillTabs` 3 tab: Tổng hợp / Theo phòng ban / Overtime (giống Organization page's Shifts/Departments/Offices).

**Filter bar** (dùng chung cả 3 tab, giống `Calendar.jsx`): period picker (nút prev/next tháng/năm mặc định + toggle "Kỳ tùy chỉnh" mở 2 `Input type=date` cho start/end — RPT-04), `Select` Phòng ban + Nhân viên (sentinel `'all'` → `undefined` param), dùng `useDepartments`/`useEmployees` hook đã có.

**Tab Tổng hợp:** gọi `getMonthlyReport`, render `Table` (Họ tên/Phòng ban/Ca/Đúng giờ/Muộn/Vắng/Chưa HT/Tổng công) — khớp design handoff.

**Tab Theo phòng ban:** KHÔNG gọi API riêng — group `Array.reduce` từ data Tổng hợp đã fetch theo `department`, hiển thị dạng thẻ (tên phòng ban, số NV, tổng đúng giờ/muộn/vắng) giống design handoff's card grid.

**Tab Overtime:** gọi endpoint OT riêng (`getOvertimeReport`, cùng params filter/kỳ), render `Table` (Họ tên/Phòng ban/Ca/Số ngày OT/Tổng giờ OT).

**Nút Xuất Excel:** gọi `exportMonthlyReport` với filter/kỳ hiện tại của tab Tổng hợp (chỉ tab Tổng hợp có export, khớp API_Doc — không có export riêng cho Overtime/Theo phòng ban).

## 4. Testing

**Backend** (`test_reports.py`, pytest + Postgres thật, theo TDD như mọi task trước):
- `resolve_period`: thiếu cả 2 cặp / thừa cả 2 cặp / `start_date > end_date` → 400 `INVALID_PERIOD`; `month+year` resolve đúng ngày đầu/cuối tháng.
- `get_monthly_report`: đếm đúng on_time/late/absent/incomplete theo status đã persist; `total_working_days` đúng theo `working_days`; filter `dept_id`/`emp_id` đúng.
- Cache 300s: gọi 2 lần trong TTL với data mới ghi thêm → vẫn trả kết quả cũ; khác params → không dính cache của params khác.
- `get_overtime_report`: OT đúng cho ngày làm việc bình thường (capped theo giờ ca chuẩn, kể cả ca overnight cộng 24h) và ngày nghỉ (toàn bộ giờ); record `incomplete`/`absent` không đóng góp.
- Export: đúng `Content-Type`/`Content-Disposition`; đọc lại file bằng `openpyxl` xác nhận đúng số dòng/cột/giá trị khớp JSON response.

**Frontend** (Vitest + RTL): đổi filter/kỳ → gọi lại API đúng params; tab Theo phòng ban group đúng từ mock data Tổng hợp; nút Xuất Excel gọi đúng endpoint (mock axios, không cần tải file thật khi test).

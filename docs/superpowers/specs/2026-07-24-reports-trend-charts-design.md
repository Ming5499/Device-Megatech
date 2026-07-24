# Biểu đồ xu hướng trong Reports (RPT-06) — Design

**Ngày:** 2026-07-24
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

Sub-project áp chót trong loạt gap P1/P2. PRD §4.7 RPT-06: "Dashboard chart — Biểu đồ cột/đường theo tháng cho Director." `Reports.jsx` hiện có 3 tab (Tổng hợp, Theo phòng ban, Overtime), tất cả chỉ hiển thị **1 kỳ báo cáo tại một thời điểm** (tháng/năm hoặc kỳ tùy chỉnh) — không có view nào cho thấy xu hướng qua nhiều tháng.

**Quyết định đã chốt lúc brainstorm:**
- Thêm dependency `recharts` (dự án hiện chưa có thư viện chart nào) thay vì tự vẽ SVG/CSS.
- Chart hiển thị cả 2: cột nhóm (đúng giờ/muộn/vắng) + đường (giờ OT), 6 tháng gần nhất, cố định (không có bộ chọn số tháng ở bản đầu).

**Ngoài scope của spec này:**
- GPS-05 — sub-project riêng, brainstorm sau nếu cần.
- Bộ chọn số tháng tùy chỉnh (3/6/12) — để sau nếu cần, bản đầu cố định 6 tháng.

## 1. Backend — `GET /api/reports/trend`

**Files:**
- Modify: `backend/app/services/report_service.py`
- Modify: `backend/app/api/reports.py`
- Test: `backend/tests/test_reports.py`

**Interfaces:**
- Produces: `report_service.get_report_trend(db: AsyncSession, months: int, dept_id: str | None, emp_id: str | None) -> dict` — trả `{"months": [{"month": int, "year": int, "label": "MM/YYYY", "on_time": int, "late": int, "absent": int, "incomplete": int, "overtime_hours": float}, ...]}`, sắp cũ→mới, kết thúc ở tháng hiện tại.
- Route: `GET /api/reports/trend?months=6&dept_id=&emp_id=`, `require_role("DIRECTOR", "HR")` (giống `/monthly`, `/overtime`).

**Thuật toán:** với mỗi tháng trong N tháng gần nhất (bao gồm tháng hiện tại), gọi lại `get_monthly_report_cached` (đã có cache 5 phút) và `get_overtime_report` (đã có) cho đúng khoảng ngày của tháng đó + cùng `dept_id`/`emp_id` filter, cộng tổng `on_time`/`late`/`absent`/`incomplete` từ `records` của monthly report, và tổng `hours` từ `records` của overtime report. Không viết lại bất kỳ logic tính status/OT nào — chỉ tổng hợp thêm 1 lớp theo tháng trên kết quả đã có.

## 2. Frontend — Tab "Biểu đồ" trong `Reports.jsx`

**Files:**
- Modify: `frontend/package.json` — thêm `recharts`.
- Create: `frontend/src/api/reports.js` — thêm `getReportTrend(params)`.
- Create: `frontend/src/hooks/useReportTrend.js` — giống pattern `useMonthlyReport`/`useOvertimeReport` đã có.
- Modify: `frontend/src/pages/Reports.jsx`.
- Test: `frontend/src/pages/Reports.test.jsx`.

Thêm tab `'trend'` vào `PillTabs` hiện có. Nội dung tab dùng cùng `deptFilter`/`empFilter` đã có (không dùng `month`/`year`/kỳ tùy chỉnh vì trend luôn cố định 6 tháng gần nhất):
- Bar chart nhóm (recharts `BarChart`): 3 series đúng giờ/muộn/vắng theo `label` (trục X = tháng).
- Line chart (recharts `LineChart`): 1 series giờ OT theo `label`.

**Trước khi viết code chart thật:** dùng skill `dataviz` để chọn màu/mark nhất quán với design system hiện có (không tự chọn màu tùy tiện).

## 3. Testing

**Backend:**
- `months=3`, không filter → trả đúng 3 tháng, đúng tổng on_time/late/absent/incomplete/overtime_hours mỗi tháng (so khớp với gọi trực tiếp `get_monthly_report`/`get_overtime_report` cho từng tháng).
- Có filter `dept_id`/`emp_id` → áp dụng đúng, khớp với monthly/overtime report cùng filter.
- Tháng không có bản ghi nào → trả `0` cho mọi field, không lỗi.
- Role EMPLOYEE/GUARD → `403`.

**Frontend:** chuyển sang tab "Biểu đồ" → gọi đúng `getReportTrend` với filter hiện tại; chart render đúng dữ liệu từ mock response (kiểm tra qua DOM, không chỉ mock được gọi).

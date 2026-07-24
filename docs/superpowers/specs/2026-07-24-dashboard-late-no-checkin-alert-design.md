# Dashboard — banner cảnh báo chưa chấm công quá 30 phút (DASH-06) — Design

**Ngày:** 2026-07-24
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

Tiếp tục loạt gap P1/P2 sau khi hoàn thành SMTP + reset-password email. PRD §4.2 DASH-06: "Alert vắng — Badge/banner cảnh báo số nhân viên chưa chấm công sau 30 phút vào ca." `dashboard_service._compute_dashboard_summary` đã tính sẵn `stats.absent` (số NV vắng nguyên ngày, không phân biệt thời điểm), nhưng field này **chưa từng được `Dashboard.jsx` render** — và ngữ nghĩa của nó khác DASH-06 (không có yếu tố thời gian "30 phút sau giờ vào ca"). Sub-project này thêm một field mới, tách biệt, thay vì tái định nghĩa `stats.absent`.

**Ngoài scope của spec này:**
- Không đổi/xoá `stats.absent` hiện có (vẫn tính, vẫn không hiển thị — không thuộc sub-project này).
- Banner không có danh sách tên NV cụ thể, chỉ hiển thị số lượng — theo đúng chữ PRD.
- Banner không tự ẩn khi hết giờ ca (quyết định trong lúc brainstorm — xem phần Thuật toán bên dưới).

## 1. Backend — `dashboard_service.py`

**Files:**
- Modify: `backend/app/services/dashboard_service.py`
- Test: `backend/tests/test_dashboard.py`

**Interfaces:**
- Modify: `_compute_dashboard_summary(db: AsyncSession, now: datetime | None = None) -> dict` — thêm tham số `now` (mặc định `datetime.now(VN_TZ)` nếu không truyền), theo đúng pattern `remote_checkin` (`attendance_service.py:383`) đã dùng để test được các mốc thời gian tương đối mà không phụ thuộc đồng hồ thật lúc chạy test.
- Response thêm field mới: `stats.late_no_checkin: int`.

**Thuật toán:**

Với mỗi nhân viên active có `shift_id`:
- **Ca không qua đêm:** nếu `isoweekday(today) in shift.working_days` VÀ `now >= datetime.combine(today, shift.start_time) + 30 phút` VÀ nhân viên chưa có `check_in_time` nào trong `attendance_records` ngày hôm nay → tính vào `late_no_checkin`.
- **Ca qua đêm** (`shift.is_overnight = True`): kiểm tra thêm occurrence bắt đầu **hôm qua** — nếu `isoweekday(yesterday) in shift.working_days` VÀ `now >= datetime.combine(yesterday, shift.start_time) + 30 phút` VÀ nhân viên chưa có `check_in_time` nào trong `attendance_records` ngày **hôm qua** (đúng ca đó) → tính vào `late_no_checkin`. Đây là cách date-anchoring nhất quán với `remote_checkin`/`_find_attendance_record`'s overnight lookback convention hiện có (record của ca qua đêm nằm ở ngày ca *bắt đầu*, không phải ngày hiện tại).
- Dùng `set` các `employee_id` để không đếm trùng nếu (về lý thuyết) cả 2 occurrence cùng khớp.
- Cần 1 query nhỏ bổ sung lấy `attendance_records` của **hôm qua**, giới hạn `shift_id IN (...)` chỉ các ca có `is_overnight=True` — không quét toàn bộ dữ liệu hôm qua.
- **Quyết định:** banner không có cutoff khi hết giờ ca (`end_time`) — một khi đã tính là "chưa chấm công quá 30 phút", vẫn tính tới khi họ chấm công hoặc hết ngày, nhất quán với cách các field `stats` khác trong file này hoạt động (không có logic "tự hết hạn" nào tương tự).

## 2. Frontend — `Dashboard.jsx`

**Files:**
- Modify: `frontend/src/pages/Dashboard.jsx`
- Test: `frontend/src/pages/Dashboard.test.jsx`

Banner cảnh báo — full-width, tông màu warning (dùng cùng bảng màu với `Badge`'s `warning` tone: `bg-warning-tint text-[#8A6D1A]`) — chỉ render khi `data.stats.late_no_checkin > 0`, đặt ngay trên hàng KPI cards hiện có. Nội dung: `"⚠ {n} nhân viên chưa chấm công quá 30 phút vào ca"` (số ít/số nhiều không cần phân biệt trong tiếng Việt).

## 3. Testing

**Backend** (`test_dashboard.py`, gọi `dashboard_service._compute_dashboard_summary(db_session, now=...)` trực tiếp để kiểm soát thời điểm chính xác, tránh flaky theo giờ chạy test thật — theo đúng lý do đã có precedent trong `remote_checkin`'s tests):
- Ca thường, `now` = 35 phút sau `start_time` hôm nay, chưa chấm công → `late_no_checkin >= 1`.
- Ca thường, `now` = 10 phút sau `start_time` (chưa đủ 30 phút) → không tính.
- Ca thường, đã có `check_in_time` hôm nay → không tính dù `now` đã qua 30 phút.
- Ca qua đêm, `now` = hôm nay sáng sớm, occurrence bắt đầu **hôm qua** tối qua đã quá 30 phút, chưa chấm công (không có record ngày hôm qua) → tính đúng.
- Ca không rơi vào `working_days` hôm nay lẫn hôm qua → không tính.

**Frontend:** banner hiện đúng nội dung khi `stats.late_no_checkin > 0`; không render gì khi `= 0` (không để lại khoảng trống/div rỗng).

# KIOSK-03 — Ghi chú "cần chú ý" tại kiosk — Design

**Ngày:** 2026-07-25
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

KIOSK-03 trong PRD gốc (§4.10, P0): "Cảnh báo blacklist — Banner đỏ nổi bật nếu NV trong danh sách cần chú ý". Bị cắt khỏi Phase 1 (`docs/decisions.md`, 2026-07-18): PRD không định nghĩa "blacklist" là gì, quyết định lúc đó là hoãn sang Phase 2 khi có yêu cầu nghiệp vụ cụ thể.

**Khảo sát trước khi thiết kế:** nhân viên nghỉ việc (`is_active=false`) đã bị loại khỏi kiosk hoàn toàn — không tìm thấy khi search (`kiosk_service.list_kiosk_employees`, dòng `Employee.is_active == True`), không check-in được (`kiosk_manual_attendance` từ chối nếu `not employee.is_active`). Vì vậy "blacklist" không thể là danh sách nhân viên nghỉ việc — phải là một khái niệm khác cho nhân viên **vẫn đang active**.

**Quyết định đã chốt lúc brainstorm:**
- Ý nghĩa: nhắc nhở hành chính (VD: "nhắc gặp HR gấp", "thiếu giấy tờ nộp lại") — **không** phải cảnh báo kỷ luật/an ninh.
- Màu banner: **vàng** (token `warning`), không dùng đỏ như PRD gốc ghi — đỏ dễ khiến bảo vệ hiểu nhầm là cảnh báo nguy hiểm, sai tinh thần "nhắc nhở hành chính" đã chốt.
- Người quản lý: HR/Director, qua form sửa nhân viên hiện có (`Employees.jsx`) — không tạo màn hình riêng.
- Vòng đời: banner tự ẩn sau khi bảo vệ đã thấy đúng 1 lần (không phải hiện mãi tới khi ai đó xoá thủ công, cũng không phải hết hạn theo thời gian).

**Ngoài phạm vi:**
- Không audit log riêng cho việc sửa `attention_note` (khác việc sửa bản ghi chấm công — `audit_logs` không mở rộng cho việc này).
- Không cho nhân viên tự xem ghi chú của mình (chỉ HR/Director/bảo vệ tại kiosk).
- Không hỗ trợ nhiều ghi chú/lịch sử — chỉ 1 ghi chú hiện tại, ghi đè khi sửa.
- Không lên lịch/hẹn giờ tự xoá ghi chú theo ngày.
- Không áp dụng cho `list_kiosk_employees` (gõ tìm tên trong luồng "NV quên thẻ") — chỉ áp dụng khi có **sự kiện chấm công thật** xảy ra (real-time device event hoặc check-in/check-out thủ công), khớp đúng ngữ cảnh KIOSK-02/03 trong PRD.

## 1. Schema — `employees` thêm 2 cột

**Files:**
- Modify: `docs/fuwa_ams_erd.sql` (mục employees, thêm comment tham chiếu quyết định + ngày, theo đúng tiền lệ `kiosk_tokens`/`visitor_logs`)
- Create: migration mới `backend/migrations/versions/0005_employee_attention_note.py`
- Modify: `backend/app/models/employee.py`

```sql
ALTER TABLE employees
    ADD COLUMN attention_note               TEXT,
    ADD COLUMN attention_note_acknowledged_at TIMESTAMPTZ;

COMMENT ON COLUMN employees.attention_note IS 'Ghi chú nhắc nhở hành chính hiển thị cho bảo vệ tại kiosk khi NV chấm công (KIOSK-03, thêm 2026-07-25, xem docs/decisions.md) — không phải cảnh báo kỷ luật/an ninh.';
COMMENT ON COLUMN employees.attention_note_acknowledged_at IS 'NULL = ghi chú đang chờ hiện ở kiosk (chưa từng hiện từ lần đặt/sửa gần nhất). Set = NOW() ngay khi ghi chú được trả về trong 1 response tới kiosk lần đầu tiên.';
```

Cả 2 cột nullable, không cần backfill, không ràng buộc CHECK/FK mới.

## 2. Backend — đặt/sửa ghi chú (HR/Director)

**Files:**
- Modify: `backend/app/schemas/employee.py` (`EmployeeUpdate`)
- Modify: `backend/app/services/employee_service.py` (`update_employee`)
- Test: `backend/tests/test_employees.py`

`EmployeeUpdate` thêm field optional `attention_note: str | None = None` (giữ nguyên `exclude_unset=True` pattern hiện có — chỉ áp dụng khi field thực sự có trong request body, giống mọi field khác của endpoint này).

Trong `update_employee`, sau khi lấy `updates` dict như hiện tại: nếu `"attention_note" in updates` **và** giá trị mới khác `employee.attention_note` hiện tại (kể cả trường hợp mới là `None`/chuỗi rỗng để xoá), set thêm `employee.attention_note_acknowledged_at = None` trong cùng lượt update — reset trạng thái "chưa hiện" mỗi khi nội dung ghi chú thực sự thay đổi (kể cả xoá, để nếu HR gõ lại y hệt note cũ sau khi đã ẩn thì lại được coi là "ghi chú mới", còn nếu PATCH gửi lại đúng giá trị hiện tại thì không reset, giữ nguyên hành vi "không đổi gì" nhất quán với cách `update_settings`/`update_shift` đã xử lý field không đổi).

## 3. Backend — hiện ghi chú tại 2 điểm chạm kiosk

**Files:**
- Modify: `backend/app/services/kiosk_service.py` (`get_recent_events`, `kiosk_manual_attendance`)
- Test: `backend/tests/test_kiosk.py`

**`get_recent_events`:** JOIN thêm `Employee.attention_note`, `Employee.attention_note_acknowledged_at`. Với mỗi dòng có `attention_note IS NOT NULL AND attention_note_acknowledged_at IS NULL`: thêm field `"attention_note": <nội dung>` vào dict trả về (dòng khác không có field này, hoặc `None` — frontend chỉ hiện banner khi field khác `None`/rỗng). Sau khi build xong toàn bộ list, `UPDATE employees SET attention_note_acknowledged_at = NOW() WHERE id IN (<danh sách employee_id vừa hiện ghi chú>)` — 1 câu update duy nhất, tránh N+1.

**`kiosk_manual_attendance`:** sau khi tạo/toggle bản ghi thành công (trước khi return), kiểm tra `employee.attention_note`/`attention_note_acknowledged_at` (đã có sẵn `employee` object trong hàm). Nếu pending: thêm `"attention_note"` vào dict kết quả trả về, set `employee.attention_note_acknowledged_at = datetime.now(timezone.utc)`, `db.add(employee)` — commit chung với transaction ghi bản ghi chấm công đã có sẵn trong hàm (không tạo transaction riêng).

## 4. Frontend — `Employees.jsx`

**Files:**
- Modify: `frontend/src/pages/Employees.jsx`

Thêm `Input` "Ghi chú cần chú ý" (placeholder gợi ý ngắn, VD "VD: Nhắc gặp HR gấp") vào form thêm/sửa nhân viên, cạnh các field hiện có, optional — không validate bắt buộc. Trong cột "Thao tác" hoặc cạnh tên NV ở bảng danh sách: nếu `employee.attention_note` khác rỗng **và** `attention_note_acknowledged_at` là `null` (đang chờ hiện), hiện 1 `Badge` nhỏ tone `warning` (VD text "Chờ thông báo") để HR biết ghi chú chưa tới tay bảo vệ; nếu đã acknowledged (đã hiện), không hiện badge (ghi chú vẫn còn trên hồ sơ, chỉ là "đã thông báo rồi").

`GET /api/employees` (list) cần trả thêm `attention_note`/`attention_note_acknowledged_at` để bảng có dữ liệu hiện badge — kiểm tra response hiện tại của endpoint này, thêm 2 field nếu chưa có (không đổi shape các field khác).

## 5. Frontend — `Kiosk.jsx`

**Files:**
- Modify: `frontend/src/pages/Kiosk.jsx`

**Danh sách "CHECK-IN GẦN ĐÂY":** dòng nào có `e.attention_note` (khác `null`/rỗng) đổi từ nền trắng thường sang tone `warning` (`bg-warning-tint`, border `warning`), thêm dòng text nhỏ hiện `e.attention_note` bên dưới tên/phòng ban.

**Kết quả "NV quên thẻ" (`manualResult`):** nếu response có `attention_note`, hiện thêm 1 dòng cảnh báo tone `warning` (khác màu `text-success` hiện có cho dòng "Đã ghi nhận: ...") ngay dưới kết quả check-in/check-out.

## 6. Testing

**Backend:**
- `update_employee`: đặt `attention_note` mới → `attention_note_acknowledged_at` reset về `NULL`; PATCH gửi lại đúng giá trị hiện tại → `acknowledged_at` không đổi (nếu đã có giá trị trước đó); xoá `attention_note` (gửi `""`  hoặc `null`) → cũng reset `acknowledged_at` về `NULL` (không quan trọng vì note rỗng thì không hiện gì, nhưng verify không crash).
- `get_recent_events`: event của NV có note pending → response có field `attention_note`, và gọi lại `get_recent_events` lần 2 (cùng dữ liệu) → field đó **không còn** trong response lần 2 (đã acknowledged). Event của NV không có note → không có field `attention_note` trong dict (hoặc `None`).
- `kiosk_manual_attendance`: check-in NV có note pending → kết quả trả về có `attention_note`; check-out lần tiếp theo cùng NV (note đã acknowledged từ lần check-in) → kết quả không còn `attention_note`.

**Frontend:**
- `Employees.jsx`: nhập ghi chú vào form, lưu → gọi API đúng field; bảng hiện badge "Chờ thông báo" khi `attention_note_acknowledged_at` là `null` và ẩn khi đã có giá trị.
- `Kiosk.jsx`: dòng recent-events có `attention_note` → render tone vàng + text ghi chú; dòng không có → render bình thường như cũ (test hồi quy, không đổi assertion cũ). Kết quả "NV quên thẻ" có `attention_note` → hiện dòng cảnh báo vàng.

# DEV-09 — Đăng ký vân tay/khuôn mặt từ web — Design

**Ngày:** 2026-07-25
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

DEV-09 trong PRD (§4.9, P2): "Ghi vân tay/khuôn mặt từ web (gọi command xuống thiết bị)" — nằm ngoài scope Phase 1 ban đầu (PRD §7), không phải gap phát sinh.

**Khảo sát trước khi thiết kế:**
- Đọc qua `docs/zkteco/zkteco_attendance/` (tích hợp ZKTeco ↔ Odoo đã chạy thật của người dùng) để tham khảo. Xác nhận model thiết bị thật khớp PRD: **SenseFace 4A**, thuật toán ZKFinger VX13.0 (vân tay) + ZKFace VX4.0 (khuôn mặt).
- Người dùng xác nhận: khi triển khai thật cho Megatech, thiết bị dùng giao thức **ADMS** (khớp code hiện tại của Fuwa AMS) — dù ảnh chụp máy demo đang set "Giao thức PUSH", đó không phải cấu hình triển khai thật.
- Tham chiếu Odoo **chưa từng gửi lệnh xuống máy thật** — `GET /iclock/getrequest`/`POST /iclock/devicecmd` bên đó chỉ là stub trả `OK`, comment code ghi rõ "chưa gửi lệnh thực". Cú pháp lệnh `STARTENROLL` chưa được validate ở bất kỳ hệ thống nào trước đây.
- Fuwa AMS hiện tại **đã có hạ tầng gửi lệnh hoạt động thật** (`device_commands`, `enqueue_command`, `/iclock/getrequest` lấy lệnh pending theo `C:{id}:{command_text}`, `/iclock/devicecmd` nhận kết quả) — đã dùng cho `sync_device_time`/`sync_user_to_device`. DEV-09 tái dùng nguyên hạ tầng này, chỉ thêm loại lệnh mới.
- Handshake hiện tại (`GET /iclock/cdata`) set `TransFlag=TransData AttLog` — máy chỉ được yêu cầu báo cáo lượt chấm công, **không** được yêu cầu báo cáo kết quả đăng ký sinh trắc học. Cần mở rộng.

**Rủi ro đã biết, chấp nhận (không có quyền truy cập máy thật để validate phiên này):**
- Cú pháp lệnh `STARTENROLL PIN=<pin>&BACKUPNUM=<n>` là quy ước phổ biến trong tài liệu/cộng đồng ADMS, **chưa verify trên phần cứng SenseFace 4A thật**.
- Giá trị `BACKUPNUM` dùng cho từng loại sinh trắc học (vân tay vs khuôn mặt) cũng theo quy ước tài liệu phổ biến, **chưa verify**.
- Định dạng dữ liệu máy đẩy về khi hoàn tất đăng ký (`table=FP`/`table=FACE`) chưa verify — xử lý ở mức tối thiểu (chỉ tin cậy field đầu tiên = PIN, bỏ qua phần còn lại) để giảm rủi ro sai định dạng.
- → Ghi vào `docs/decisions.md`: cần test trên máy SenseFace 4A thật trước khi coi tính năng này là production-ready.

**Quyết định đã chốt lúc brainstorm:**
- Hỗ trợ cả vân tay **và** khuôn mặt (không chỉ vân tay).
- Fuwa AMS **không lưu dữ liệu sinh trắc học thô** (template) — chỉ ghi nhận thời điểm đăng ký thành công. Máy chấm công là nơi lưu trữ/đối chiếu duy nhất.
- Không đồng bộ template giữa nhiều thiết bị — 1 NV đăng ký ở máy nào chỉ máy đó nhận diện được.
- Không polling tự động ở frontend — HR làm mới trang để thấy trạng thái cập nhật.

## 1. Schema — `employees` thêm 2 cột trạng thái

**Files:**
- Modify: `docs/fuwa_ams_erd.sql`
- Create: migration `backend/migrations/versions/0006_biometric_enrollment.py`
- Modify: `backend/app/models/employee.py`

```sql
ALTER TABLE employees
    ADD COLUMN fingerprint_enrolled_at TIMESTAMPTZ,
    ADD COLUMN face_enrolled_at        TIMESTAMPTZ;

COMMENT ON COLUMN employees.fingerprint_enrolled_at IS 'Thời điểm NV hoàn tất đăng ký vân tay tại thiết bị gần nhất (DEV-09, thêm 2026-07-25, xem docs/decisions.md). NULL = chưa đăng ký. Không lưu template vân tay — máy chấm công là nơi lưu trữ/đối chiếu duy nhất.';
COMMENT ON COLUMN employees.face_enrolled_at IS 'Thời điểm NV hoàn tất đăng ký khuôn mặt tại thiết bị gần nhất (DEV-09, thêm 2026-07-25, xem docs/decisions.md). NULL = chưa đăng ký. Không lưu template khuôn mặt.';
```

Cả 2 cột nullable, không CHECK/FK, không backfill.

## 2. Backend — gửi lệnh kích hoạt chế độ đăng ký

**Files:**
- Modify: `backend/app/services/device_service.py`
- Modify: `backend/app/api/employees.py`
- Modify: `backend/app/schemas/employee.py`
- Test: `backend/tests/test_employees.py`

Trong `device_service.py`, thêm hằng số và hàm mới (đặt cạnh `sync_user_to_device`):

```python
BIOMETRIC_BACKUPNUM = {"fingerprint": 1, "face": 50}


async def start_biometric_enrollment(db: AsyncSession, device_id: str, employee: Employee, biometric_type: str) -> DeviceCommand:
    backupnum = BIOMETRIC_BACKUPNUM[biometric_type]
    command_text = f"STARTENROLL PIN={employee.device_user_id}&BACKUPNUM={backupnum}"
    cmd = await enqueue_command(db, device_id, command_text)
    await db.commit()
    return cmd
```

`BIOMETRIC_BACKUPNUM` tách riêng thành hằng số ở đầu file — nếu test trên máy thật cho ra giá trị `BACKUPNUM` khác, chỉ cần sửa 1 dòng, không phải sửa lại logic.

Schema mới trong `schemas/employee.py`:

```python
class BiometricEnrollmentRequest(BaseModel):
    device_id: str
    biometric_type: Literal["fingerprint", "face"]
```

Route mới trong `api/employees.py` (role HR/Director, cùng pattern với route `/photo` đã có):

```python
@router.post("/{employee_id}/enroll-biometric")
async def enroll_biometric(
    employee_id: str,
    payload: BiometricEnrollmentRequest,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    employee = await employee_service.get_employee_or_404(db, employee_id)
    if not employee.device_user_id:
        raise AppError(400, "NO_DEVICE_USER_ID", "Nhân viên chưa có Mã nhân viên (Device User ID)")
    await device_service.get_device_or_404(db, payload.device_id)
    cmd = await device_service.start_biometric_enrollment(db, payload.device_id, employee, payload.biometric_type)
    return success_response({"command_id": cmd.id, "message": "Đã gửi lệnh — yêu cầu nhân viên tới thiết bị để hoàn tất đăng ký"})
```

(`employee.device_user_id` bắt buộc vì đây chính là `PIN` dùng trong lệnh `STARTENROLL` — nhân viên chưa có Device User ID thì không có PIN để gửi lệnh cho đúng người trên máy.)

`to_employee_out` (đã sửa ở KIOSK-03) thêm 2 field:

```python
"fingerprint_enrolled_at": employee.fingerprint_enrolled_at.isoformat() if employee.fingerprint_enrolled_at else None,
"face_enrolled_at": employee.face_enrolled_at.isoformat() if employee.face_enrolled_at else None,
```

## 3. Backend — mở rộng TransFlag + nhận kết quả đăng ký

**Files:**
- Modify: `backend/app/api/webhook.py`
- Test: `backend/tests/test_webhook.py`

Đổi 1 dòng trong `device_handshake`:

```python
f"TransFlag=TransData AttLog EnrollFP FACE\n"
```

Thêm nhánh xử lý đầu `receive_attlog` (trước khi vào logic parse ATTLOG hiện có — không đổi code ATTLOG cũ):

```python
    if table in ("FP", "FACE"):
        return await _handle_biometric_enrollment_push(db, device, table, body)
```

(cần đọc `body` trước dòng này — đổi thứ tự: đọc `body` ngay sau khi xác định `device`, dùng chung cho cả 2 nhánh thay vì đọc lại.)

Hàm mới trong cùng file:

```python
async def _handle_biometric_enrollment_push(db: AsyncSession, device: Device, table: str, body: str) -> PlainTextResponse:
    """Máy đẩy về khi 1 NV hoàn tất đăng ký vân tay/khuôn mặt tại máy.

    Định dạng dòng chưa verify trên phần cứng thật — chỉ tin cậy field đầu
    tiên (PIN) để giảm rủi ro parse sai nếu định dạng thực tế khác quy ước
    tài liệu đã tham khảo. Không lưu phần dữ liệu template còn lại.
    """
    field = "fingerprint_enrolled_at" if table == "FP" else "face_enrolled_at"
    now = datetime.now(timezone.utc)
    updated = 0
    for line in body.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        pin = line.split("\t")[0].strip()
        if not pin:
            continue
        result = await db.execute(
            select(Employee).where(Employee.device_user_id == pin, Employee.is_active == True)  # noqa: E712
        )
        employee = result.scalar_one_or_none()
        if employee is not None:
            setattr(employee, field, now)
            updated += 1

    device.last_online_at = now
    await db.commit()
    return PlainTextResponse(f"OK: {updated}")
```

Thêm import `Employee` vào đầu `webhook.py` (`from app.models.employee import Employee` — model đã tồn tại, dùng ở nhiều file khác rồi, chỉ thiếu import trong file này).

## 4. Frontend — `Employees.jsx`

**Files:**
- Modify: `frontend/src/pages/Employees.jsx`
- Modify: `frontend/src/api/employees.js`
- Test: `frontend/src/pages/Employees.test.jsx`

`api/employees.js` thêm:

```jsx
export async function enrollBiometric(id, payload) {
  const { data } = await api.post(`/api/employees/${id}/enroll-biometric`, payload);
  return data.data;
}
```

Trong `Employees.jsx`:
- Thêm nút "Đăng ký sinh trắc học" ở cột Thao tác (cạnh nút "Sửa"/"Đặt lại MK" đã có) — chỉ hiện khi `e.device_user_id` khác rỗng (khớp ràng buộc backend).
- Mở modal (state cục bộ trong `Employees.jsx`, cùng pattern với modal thêm/sửa NV đã có) chọn: Loại (`Select` — Vân tay / Khuôn mặt), Thiết bị (`Select` — danh sách thiết bị lấy qua hook `useDevices` đã có sẵn ở `frontend/src/hooks/useDevices.js`, mặc định lọc theo `office_id` của NV nếu có).
- Gọi `enrollBiometric(id, { device_id, biometric_type })`, hiện message "Đã gửi lệnh — yêu cầu nhân viên tới thiết bị để hoàn tất đăng ký" (khớp message backend).
- Bảng danh sách: 2 `Badge` nhỏ tone `success`/`neutral` cạnh tên NV (hoặc cột riêng) hiện "Vân tay ✓"/"Khuôn mặt ✓" khi field tương ứng khác `null`, ẩn khi `null` (không hiện badge "chưa đăng ký" — chỉ hiện khi đã có, tránh rối bảng).

## 5. Testing

**Backend:**
- `start_biometric_enrollment`: tạo đúng `command_text` cho từng loại (`BACKUPNUM=1` cho fingerprint, `BACKUPNUM=50` cho face).
- `POST /api/employees/{id}/enroll-biometric`: 200 + queue đúng lệnh khi NV có `device_user_id`; 400 `NO_DEVICE_USER_ID` khi không có; 404 khi thiết bị không tồn tại; role EMPLOYEE bị 403.
- `receive_attlog` với `table=FP`: parse đúng PIN, set `fingerprint_enrolled_at`, không đụng `face_enrolled_at`; PIN không khớp NV nào → không lỗi, không update; multi-line → update đúng nhiều NV.
- `receive_attlog` với `table=FACE`: tương tự, set `face_enrolled_at`.
- `receive_attlog` với `table=ATTLOG` (test cũ): vẫn pass nguyên trạng — xác nhận nhánh mới không phá luồng cũ.
- `device_handshake`: response chứa `TransFlag=TransData AttLog EnrollFP FACE`.

**Frontend:**
- Bấm "Đăng ký sinh trắc học" → chọn loại + thiết bị → Lưu → gọi `enrollBiometric` đúng payload.
- Nút không hiện khi NV chưa có `device_user_id`.
- Badge "Vân tay ✓"/"Khuôn mặt ✓" hiện đúng theo `fingerprint_enrolled_at`/`face_enrolled_at`, ẩn khi `null`.

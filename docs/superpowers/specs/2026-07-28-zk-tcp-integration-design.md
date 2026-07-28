# Tích hợp TCP/SDK ZKTeco (enroll từ xa + xoá NV khỏi máy) — Design

**Ngày:** 2026-07-28
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

DEV-09 (đăng ký sinh trắc học từ xa qua web, `docs/decisions.md` 2026-07-25) được code dựa trên giả định `STARTENROLL` là một lệnh ADMS text gửi qua kênh command-queue hiện có (`GET /iclock/getrequest` / `POST /iclock/devicecmd`) — giống hệt cách `DATA UPDATE USERINFO` (sync nhân viên) đã dùng thành công.

Test trên máy ZKTeco SenseFace 4A thật (serial `PYA8252900147`, mượn ngày 2026-07-28) xác nhận giả định này **sai**: máy trả `Return=-1002` ("Device Not Support"). Tra cứu giao thức cộng đồng (zk-protocol, pyzk) xác nhận `STARTENROLL` (`CMD_STARTENROLL`) thực chất là lệnh **nhị phân** thuộc giao thức TCP/SDK riêng (cổng 4370, dùng "Mã số kết nối"/comm key), hoàn toàn tách biệt khỏi giao thức ADMS/Push (text, qua `GET /iclock/getrequest`) mà Fuwa AMS đang implement. Chi tiết đầy đủ: `docs/decisions.md` (2026-07-28, `[backend, devices]`, entry thứ 2 trong ngày).

Sub-project này thêm một kênh kết nối TCP/SDK riêng để làm được 2 việc ADMS không làm được:
1. Kích hoạt chế độ đăng ký vân tay/khuôn mặt từ xa (hoàn thiện nốt DEV-09).
2. Xoá nhân viên khỏi máy khi cần (tính năng có trong tài liệu thiết kế gốc từ M2, `docs/HIS_ZKTeco_Fuwa_AMS_v1.0.md` §4, nhưng chưa từng được code).

**Quyết định phạm vi (đã thống nhất khi brainstorm):**
- Sync nhân viên (`Sync NV`) và sync giờ (`sync-time`) **giữ nguyên qua ADMS** — đã xác nhận hoạt động đúng trên máy thật ngay trong phiên test hôm nay, không có lý do để đổi.
- TCP/SDK **chỉ** dùng cho 2 việc ADMS không làm được: kích hoạt enroll, xoá NV khỏi máy.
- Dùng thư viện `pyzk` (PyPI, MIT license) thay vì tự viết giao thức nhị phân từ đầu — lý do: giao thức ZKTeco có nhiều chi tiết dễ sai (đã chứng minh 2 lần trong phiên test hôm nay: `DATA SETUP User` sai tên field, `STARTENROLL` sai cả kênh giao tiếp), `pyzk` đã được cộng đồng kiểm chứng qua nhiều model máy.

## 1. Data model

### 1.1. Cột mới trên bảng `devices`

| Cột | Kiểu | Ghi chú |
|---|---|---|
| `comm_key` | INTEGER NOT NULL DEFAULT 0 | "Mã số kết nối"/comm key của giao thức TCP/SDK (cổng 4370), cấu hình trên chính màn hình máy (menu Kết nối PC). Mỗi máy có thể khác nhau. `0` = không mật khẩu (mặc định `pyzk`). |

Cần thêm vào `docs/fuwa_ams_erd.sql` (bảng `devices`, §8 hoặc số thứ tự tương ứng hiện tại) + migration Alembic mới + log vào `docs/decisions.md` theo đúng convention.

### 1.2. Endpoint sửa thiết bị (gap có sẵn, không liên quan trực tiếp TCP nhưng cần để dùng được `comm_key`)

Hiện tại `backend/app/api/devices.py` chỉ có `GET`/`POST` (tạo mới) — không có cách sửa `ip_address`/`port`/`comm_key` của thiết bị đã tạo từ web. Thêm:

- **`PATCH /api/devices/{id}`** — partial update, cùng pattern đã dùng cho `shifts`/`offices`/`settings` (`require_role("DIRECTOR")`, chỉ áp dụng field nào có gửi lên, bỏ qua `None` tường minh giống `update_settings` đã sửa 2026-07-24). Cho phép sửa `name`, `ip_address`, `port`, `comm_key`, `office_id`.

## 2. Module TCP client

**File mới:** `backend/app/services/zk_tcp_client.py` — bọc các lời gọi `pyzk` (đồng bộ/blocking), không tự mở session DB, chỉ nhận tham số kết nối + dữ liệu nghiệp vụ thuần.

```python
def trigger_enrollment(ip: str, port: int, comm_key: int, device_user_id: str, biometric_type: str,
                        zk_factory=None) -> EnrollResult:
    """Kết nối tới máy, tìm uid nội bộ khớp device_user_id (qua conn.get_users()),
    gọi conn.enroll_user(uid=..., ...) để đưa máy vào chế độ đăng ký, rồi ngắt kết nối.
    KHÔNG chờ hết chu trình quét 3 lần -- kết quả thật (fingerprint_enrolled_at/
    face_enrolled_at) đến qua kênh ADMS FP/FACE push đã có sẵn, độc lập với lệnh TCP này."""

def delete_user(ip: str, port: int, comm_key: int, device_user_id: str, zk_factory=None) -> bool:
    """Tương tự: tìm uid nội bộ, gọi conn.delete_user(uid=...)."""
```

`zk_factory` (tham số tuỳ chọn, mặc định là `pyzk.ZK` thật) — cho phép test thay bằng fake/mock, không cần máy thật để chạy CI.

**2 rủi ro kỹ thuật đã biết, cần xác nhận khi test trên máy thật (không giả định, ghi lại dù đúng hay sai):**
1. Chưa chắc `pyzk`'s `enroll_user()` trả về ngay sau khi máy vào chế độ đăng ký, hay block chờ tới khi quét đủ 3 lần (có thể vài chục giây). Thiết kế theo hướng "chỉ kích hoạt, không chờ" — nếu thực tế `pyzk` block lâu, sẽ cần chạy trong background thread riêng (fire-and-forget từ phía request) thay vì await trực tiếp trong `asyncio.to_thread`.
2. `pyzk` lịch sử tập trung vào **vân tay** (khái niệm `temp_id`/finger index 0-9 trong `enroll_user()` vốn là cho vân tay) — **chưa rõ `pyzk` có hỗ trợ kích hoạt đăng ký khuôn mặt qua đúng giao thức TCP/SDK cổ điển này không**, tuỳ model/firmware, một số máy chỉ hỗ trợ enroll khuôn mặt qua SDK/app riêng của ZKTeco (không phải giao thức mà `pyzk` implement). Nếu `pyzk` không hỗ trợ enroll khuôn mặt qua kênh này, tính năng "Đăng ký sinh trắc học → Khuôn mặt" trên web sẽ cần báo lỗi rõ ràng ("chưa hỗ trợ kích hoạt từ xa cho khuôn mặt") thay vì âm thầm gọi sai — xác nhận khi test, không giả định trước như đã từng làm với `STARTENROLL` (và đã sai).

Ghi rõ cả 2 điểm trong code comment, xác nhận thật khi test trên máy.

**Gọi từ code async:** `device_service.py` gọi các hàm trên qua `await asyncio.to_thread(zk_tcp_client.trigger_enrollment, ...)` — cùng tinh thần với `ping_device()` (asyncio-first), khác là dùng thread pool vì `pyzk` là thư viện blocking, không hỗ trợ asyncio native.

## 3. Service & API layer

### 3.1. Sửa `start_biometric_enrollment()` (`backend/app/services/device_service.py`)

Bỏ hoàn toàn `enqueue_command(f"STARTENROLL...")` (đường ADMS không dùng được, xác nhận thật trên hardware) — thay bằng gọi trực tiếp `zk_tcp_client.trigger_enrollment(...)` qua `asyncio.to_thread`, trả kết quả ngay cho API response (không qua `device_commands` polling/heartbeat nữa cho riêng lệnh này).

`POST /api/employees/{id}/enroll-biometric` (endpoint có sẵn) giữ nguyên request/response shape phía frontend, chỉ đổi implementation phía trong.

### 3.2. Hàm mới `remove_user_from_device()` + endpoint mới

`backend/app/services/device_service.py`: hàm mới gọi `zk_tcp_client.delete_user(...)` qua `asyncio.to_thread`.

**API mới:** `POST /api/employees/{id}/remove-from-device` (body `{device_id}`), `require_role("DIRECTOR", "HR")` — cùng role-gate với `enroll-biometric`.

### 3.3. Xử lý lỗi (áp dụng cho cả 2 lệnh)

| Tình huống | Response |
|---|---|
| Timeout kết nối TCP (~5s, giống `ping_device`) | `503`, `"Không kết nối được thiết bị"` |
| `device_user_id` không tồn tại trên máy (chưa Sync NV) | `404`, `"Nhân viên chưa có trên thiết bị, vui lòng Sync NV trước"` |
| Sai `comm_key` (máy từ chối kết nối) | `403`/`502` (tuỳ lỗi `pyzk` trả về), `"Sai mã số kết nối, kiểm tra lại cấu hình thiết bị"` |

## 4. Frontend

### 4.1. Trang Thiết bị (`frontend/src/pages/Devices.jsx`)

- Thêm nút **"Sửa"** trên mỗi dòng thiết bị → modal giống "Thêm thiết bị" (có thêm field "Mã số kết nối"), gọi `PATCH /api/devices/{id}`.
- Form "Thêm thiết bị" cũng thêm field "Mã số kết nối" (mặc định `0`).

### 4.2. Trang Nhân viên (`frontend/src/pages/Employees.jsx`)

Thêm nút **"Xoá khỏi thiết bị"** cạnh nút "Đăng ký sinh trắc học" có sẵn (cùng điều kiện hiện: chỉ hiện khi nhân viên có `device_user_id`) → modal chọn thiết bị → xác nhận → gọi `POST /api/employees/{id}/remove-from-device`.

**Quyết định:** đây là hành động **thủ công**, KHÔNG tự động khi soft-delete nhân viên. Lý do: hệ thống hiện không theo dõi nhân viên đã sync tới đúng những máy nào (chỉ có "Sync NV" đẩy toàn bộ NV xuống 1 máy chỉ định do người dùng chọn) — tự động hoá lúc này dễ gây tác dụng phụ trên các máy không liên quan tới nhân viên đó. Có thể cân nhắc tự động hoá sau nếu phát sinh nhu cầu thật.

## 5. Testing

**Dependency:** thêm `pyzk` (pin version cụ thể) vào `backend/requirements.txt`.

**Unit test (không cần máy thật, chạy CI bình thường):** `zk_tcp_client.py`'s `zk_factory` cho phép thay bằng fake trong `backend/tests/test_zk_tcp_client.py` — verify logic tìm `uid` theo `device_user_id`, xử lý lỗi timeout/PIN không tồn tại/sai comm_key, không cần kết nối mạng thật.

**Test trên phần cứng thật:** viết checklist mới `docs/dev09-tcp-hardware-validation-checklist.md` (theo đúng format/tinh thần `docs/dev09-hardware-validation-checklist.md` đã có) — test enroll trigger + xoá NV trên máy SenseFace 4A thật đang mượn, theo đúng quy trình đã áp dụng trong phiên làm việc hôm nay: test → nếu sai thì xác định đúng 1 điểm cần sửa (dựa vào raw response/log) → sửa → test lại → ghi kết quả vào `docs/decisions.md` dù đúng hay sai so với giả định ban đầu.

## 6. Ngoài phạm vi (không làm trong sub-project này)

- Không chuyển `sync_user_to_device`/`sync_device_time` sang TCP — giữ nguyên ADMS (đã xác nhận hoạt động đúng).
- Không tự động hoá xoá NV khỏi máy khi soft-delete nhân viên.
- Không implement các lệnh TCP khác của `pyzk` (VD `enable_device`/`disable_device`, đọc log ATTLOG qua TCP) — ngoài phạm vi 2 tính năng đã thống nhất.

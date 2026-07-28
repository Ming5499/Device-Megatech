# Tích hợp TCP/SDK ZKTeco (enroll từ xa + xoá NV khỏi máy) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm kênh kết nối TCP/SDK (cổng 4370, qua thư viện `pyzk`) tới máy ZKTeco, dùng riêng cho 2 việc mà giao thức ADMS không làm được: kích hoạt đăng ký sinh trắc học từ xa (STARTENROLL) và xoá nhân viên khỏi máy.

**Architecture:** Module mới `zk_tcp_client.py` bọc các lời gọi `pyzk` (đồng bộ/blocking) thành 2 hàm thuần (`trigger_enrollment`, `delete_user`), nhận `zk_factory` tuỳ chọn để test không cần máy thật. `device_service.py` gọi các hàm này qua `asyncio.to_thread(...)` để không chặn event loop. Sync nhân viên/sync giờ giữ nguyên qua ADMS (đã xác nhận hoạt động đúng, không đổi).

**Tech Stack:** FastAPI (async), SQLAlchemy async ORM, `pyzk` (blocking socket lib), Alembic migration, React frontend.

## Global Constraints

- Sync nhân viên (`Sync NV`) và sync giờ giữ nguyên 100% qua ADMS (`enqueue_command`) — KHÔNG đổi sang TCP. Đã xác nhận hoạt động đúng trên máy thật (2026-07-28).
- KHÔNG tự động hoá xoá NV khỏi máy khi soft-delete nhân viên — chỉ là nút thao tác thủ công, tương tự "Đăng ký sinh trắc học".
- Convention xoá mềm toàn hệ thống (`is_active=false`, không hard DELETE) không áp dụng ở đây — đây là gọi lệnh xuống thiết bị vật lý, không phải xoá bản ghi DB.
- `docs/superpowers/specs/2026-07-28-zk-tcp-integration-design.md` là spec đã duyệt — mọi quyết định phạm vi tham chiếu file này.
- `docs/decisions.md` (2026-07-28, `[backend, devices]`, 2 entry cuối) ghi lại bối cảnh: `STARTENROLL` qua ADMS trả `Return=-1002`, xác nhận cần giao thức TCP riêng.

---

### Task 1: Cột `devices.comm_key` (migration + model + ERD)

**Files:**
- Create: `backend/migrations/versions/0009_device_comm_key.py`
- Modify: `backend/app/models/device.py`
- Modify: `docs/fuwa_ams_erd.sql` (mục `devices`, khoảng dòng 226-251)

**Interfaces:**
- Produces: `Device.comm_key: int` (mapped column) — Task 2, Task 4 dùng field này.

- [ ] **Step 1: Viết migration**

`backend/migrations/versions/0009_device_comm_key.py`:
```python
"""devices.comm_key -- comm key/password cho giao thuc TCP/SDK (port 4370)

Revision ID: 0009
Revises: 0008
Create Date: 2026-07-28

"""
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE devices
            ADD COLUMN comm_key INTEGER NOT NULL DEFAULT 0
    """)
    op.execute("""
        COMMENT ON COLUMN devices.comm_key IS
        '"Ma so ket noi"/comm key cua giao thuc TCP/SDK (cong 4370, dung cho enroll tu xa + xoa NV khoi may qua pyzk). Cau hinh tren man hinh may (menu Ket noi PC). 0 = khong mat khau (mac dinh pyzk). Them 2026-07-28, xem docs/decisions.md.'
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE devices DROP COLUMN IF EXISTS comm_key")
```

- [ ] **Step 2: Chạy migration trên DB test và DB dev**

Run: `cd backend && .venv312/Scripts/alembic.exe upgrade head` (áp dụng cho `fuwa_db` theo `backend/.env`)

Kiểm tra thêm: nếu đang test/dùng qua Docker (`docker-compose.yml`), migration cần chạy trong container backend thật (`docker exec device-megatech-backend-1 alembic upgrade head`) để áp dụng đúng vào Postgres mà app thật đang dùng — xem `docs/decisions.md`/ghi chú trong phiên làm việc 2026-07-28 về việc host Postgres và Docker Postgres là 2 database khác nhau.

Expected: không lỗi, `\d devices` (psql) hiện cột `comm_key` kiểu `integer`, `NOT NULL`, default `0`.

- [ ] **Step 3: Thêm `comm_key` vào model**

`backend/app/models/device.py` — thêm sau dòng `port: Mapped[int] = mapped_column(Integer, nullable=False)`:
```python
    comm_key: Mapped[int] = mapped_column(Integer, nullable=False)
```

- [ ] **Step 4: Cập nhật ERD**

`docs/fuwa_ams_erd.sql` — trong `CREATE TABLE devices (...)`, thêm dòng sau `port`:
```sql
    comm_key            INTEGER      NOT NULL DEFAULT 0,
```
Thêm comment tương ứng ngay sau khối `COMMENT ON COLUMN devices...` đã có:
```sql
COMMENT ON COLUMN devices.comm_key       IS '"Mã số kết nối"/comm key của giao thức TCP/SDK (cổng 4370). 0 = không mật khẩu.';
```

- [ ] **Step 5: Commit**

```bash
git add backend/migrations/versions/0009_device_comm_key.py backend/app/models/device.py docs/fuwa_ams_erd.sql
git commit -m "feat: add devices.comm_key for ZKTeco TCP/SDK protocol"
```

---

### Task 2: `PATCH /api/devices/{id}` (sửa thiết bị)

**Files:**
- Modify: `backend/app/schemas/device.py`
- Modify: `backend/app/services/device_service.py`
- Modify: `backend/app/api/devices.py`
- Test: `backend/tests/test_devices.py`

**Interfaces:**
- Consumes: `Device.comm_key` (Task 1).
- Produces: `device_service.update_device(db, device_id, **fields) -> Device`; `DeviceOut` giờ có thêm field `comm_key: int`; `DeviceUpdate` schema — Task 5 (frontend) dùng.

- [ ] **Step 1: Viết test trước (PATCH thành công)**

Thêm vào `backend/tests/test_devices.py` (dùng lại `_login_as` đã có trong file):
```python
@pytest.mark.asyncio
async def test_update_device_changes_fields(client, db_session):
    token = await _login_as(client, db_session, "director-patch1@company.com")
    create_resp = await client.post(
        "/api/devices",
        json={"name": "ZKT-Old", "serial_number": "PATCH001", "ip_address": "192.168.1.50", "port": 4370},
        headers={"Authorization": f"Bearer {token}"},
    )
    device_id = create_resp.json()["data"]["id"]

    response = await client.patch(
        f"/api/devices/{device_id}",
        json={"name": "ZKT-New", "ip_address": "192.168.1.99", "comm_key": 123456},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200

    list_resp = await client.get("/api/devices", headers={"Authorization": f"Bearer {token}"})
    device = next(d for d in list_resp.json()["data"] if d["id"] == device_id)
    assert device["name"] == "ZKT-New"
    assert device["ip_address"] == "192.168.1.99"
    assert device["comm_key"] == 123456
    assert device["port"] == 4370  # không gửi lên -- giữ nguyên


@pytest.mark.asyncio
async def test_update_device_rejects_hr(client, db_session):
    director_token = await _login_as(client, db_session, "director-patch2@company.com")
    create_resp = await client.post(
        "/api/devices",
        json={"name": "ZKT-Guard", "serial_number": "PATCH002", "port": 4370},
        headers={"Authorization": f"Bearer {director_token}"},
    )
    device_id = create_resp.json()["data"]["id"]

    hr_token = await _login_as(client, db_session, "hr-patch2@company.com", role="HR")
    response = await client.patch(
        f"/api/devices/{device_id}",
        json={"name": "Hacked"},
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert response.status_code == 403
```

- [ ] **Step 2: Chạy test, xác nhận fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_devices.py -v -k "test_update_device"`
Expected: FAIL — `404 Not Found` (chưa có route `PATCH /api/devices/{id}`) hoặc lỗi tương tự.

- [ ] **Step 3: Thêm `DeviceUpdate` schema + `comm_key` vào `DeviceCreate`/`DeviceOut`**

`backend/app/schemas/device.py` — sửa `DeviceCreate` (thêm field), thêm class mới `DeviceUpdate`, thêm field vào `DeviceOut`:
```python
class DeviceCreate(BaseModel):
    name: str
    serial_number: str
    office_id: str | None = None
    ip_address: str | None = None
    port: int = Field(default=4370, ge=1, le=65535)
    comm_key: int = Field(default=0, ge=0, le=999999)

    @field_validator("ip_address")
    @classmethod
    def reject_non_device_addresses(cls, value: str | None) -> str | None:
        return _validate_ip_address(value)


class DeviceUpdate(BaseModel):
    name: str | None = None
    office_id: str | None = None
    ip_address: str | None = None
    port: int | None = Field(default=None, ge=1, le=65535)
    comm_key: int | None = Field(default=None, ge=0, le=999999)

    @field_validator("ip_address")
    @classmethod
    def reject_non_device_addresses(cls, value: str | None) -> str | None:
        return _validate_ip_address(value)
```

Thêm hàm dùng chung ngay trên `DeviceCreate` (thay cho việc lặp lại logic validator ở 2 chỗ):
```python
def _validate_ip_address(value: str | None) -> str | None:
    if value is None:
        return value
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        raise ValueError("ip_address không hợp lệ")
    if not _is_device_address(ip):
        raise ValueError("ip_address không được là loopback/link-local/multicast")
    return value
```

Sửa `DeviceOut` — thêm field:
```python
class DeviceOut(BaseModel):
    id: str
    name: str
    serial_number: str
    ip_address: str | None
    port: int
    comm_key: int
    office: RefOut | None
    last_online_at: str | None
    status: str
    firmware_version: str | None
```

- [ ] **Step 4: Thêm `update_device()` vào `device_service.py`**

Sửa `create_device()` để nhận thêm `comm_key`, thêm hàm `update_device()` ngay sau `create_device()`:
```python
async def create_device(
    db: AsyncSession, name: str, serial_number: str, office_id: str | None, ip_address: str | None,
    port: int, comm_key: int = 0,
) -> Device:
    if office_id is not None:
        office = await db.get(Office, office_id)
        if office is None:
            raise AppError(404, "OFFICE_NOT_FOUND", "Không tìm thấy cơ sở")

    device = Device(
        id=uuid.uuid4(),
        name=name,
        serial_number=serial_number,
        device_token=secrets.token_hex(32),
        office_id=office_id,
        ip_address=ip_address,
        port=port,
        comm_key=comm_key,
        last_attlog_stamp=0,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(device)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if "uq_devices_serial" in str(exc.orig):
            raise AppError(409, "SERIAL_EXISTS", "Serial number đã tồn tại")
        raise
    await db.refresh(device)
    return device


async def update_device(db: AsyncSession, device_id: str, **fields) -> Device:
    device = await get_device_or_404(db, device_id)
    if "office_id" in fields and fields["office_id"] is not None:
        office = await db.get(Office, fields["office_id"])
        if office is None:
            raise AppError(404, "OFFICE_NOT_FOUND", "Không tìm thấy cơ sở")
    for key, value in fields.items():
        if value is not None:
            setattr(device, key, value)
    device.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(device)
    return device
```

Sửa `to_device_out()` — thêm `"comm_key": device.comm_key,` vào dict trả về (ngay sau `"port": device.port,`).

- [ ] **Step 5: Thêm route `PATCH /api/devices/{id}` + sửa `create_device` route để truyền `comm_key`**

`backend/app/api/devices.py` — sửa import (`DeviceCreate` → thêm `DeviceUpdate`), sửa `create_device` route, thêm route mới ngay sau nó:
```python
from app.schemas.device import DeviceCreate, DeviceUpdate

...

@router.post("")
async def create_device(
    payload: DeviceCreate,
    current: dict = Depends(require_role("DIRECTOR")),
    db: AsyncSession = Depends(get_db),
):
    device = await device_service.create_device(
        db, payload.name, payload.serial_number, payload.office_id, payload.ip_address, payload.port,
        payload.comm_key,
    )
    return success_response(
        {
            "id": str(device.id),
            "device_token": device.device_token,
            "setup_instructions": f"Cấu hình ADMS: Server=<domain>, Port=80, Token={device.device_token}",
        }
    )


@router.patch("/{device_id}")
async def update_device(
    device_id: str,
    payload: DeviceUpdate,
    current: dict = Depends(require_role("DIRECTOR")),
    db: AsyncSession = Depends(get_db),
):
    device = await device_service.update_device(db, device_id, **payload.model_dump(exclude_unset=True))
    return success_response(await device_service.to_device_out(db, device))
```

- [ ] **Step 6: Chạy lại test, xác nhận pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_devices.py -v`
Expected: PASS toàn bộ (bao gồm cả test cũ đã có từ trước, không có test nào bị regress).

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas/device.py backend/app/services/device_service.py backend/app/api/devices.py backend/tests/test_devices.py
git commit -m "feat: add PATCH /api/devices/{id} for editing IP/port/comm_key"
```

---

### Task 3: Module `zk_tcp_client.py` (bọc `pyzk`)

**Files:**
- Modify: `backend/requirements.txt`
- Create: `backend/app/services/zk_tcp_client.py`
- Test: `backend/tests/test_zk_tcp_client.py`

**Interfaces:**
- Produces: `zk_tcp_client.EnrollResult` (dataclass, fields `ok: bool`, `error: str | None`), `zk_tcp_client.trigger_enrollment(ip, port, comm_key, device_user_id, biometric_type, zk_factory=...) -> EnrollResult`, `zk_tcp_client.delete_user(ip, port, comm_key, device_user_id, zk_factory=...) -> EnrollResult` — Task 4 dùng cả 2 hàm này.

- [ ] **Step 1: Thêm dependency**

`backend/requirements.txt` — thêm dòng mới ở cuối file:
```
pyzk==0.9
```

Run: `cd backend && .venv312/Scripts/pip.exe install pyzk==0.9`

Nếu bản `0.9` không cài được (package có thể đã lên version mới hơn trên PyPI) — chạy `pip install pyzk` không ghim version trước để xem version thật đang có, rồi ghim đúng version đó vào `requirements.txt`. Đồng thời kiểm tra tên module thật để import (`import zk` — package `pyzk` cài xong thường import bằng tên `zk`, xác nhận bằng `python -c "from zk import ZK; from zk.exception import ZKErrorConnection, ZKErrorResponse; print('ok')"` trong venv) — nếu tên khác, sửa lại import ở Step 2 cho khớp.

- [ ] **Step 2: Viết test trước (fake `zk_factory`, không cần máy thật)**

`backend/tests/test_zk_tcp_client.py`:
```python
from app.services.zk_tcp_client import trigger_enrollment, delete_user


class FakeUser:
    def __init__(self, uid, user_id):
        self.uid = uid
        self.user_id = user_id


class FakeZK:
    def __init__(self, users=None, raise_on_connect=None, raise_on_action=None):
        self._users = users or []
        self._raise_on_connect = raise_on_connect
        self._raise_on_action = raise_on_action
        self.disconnected = False
        self.enrolled = None
        self.deleted_uid = None

    def connect(self):
        if self._raise_on_connect:
            raise self._raise_on_connect

    def get_users(self):
        return self._users

    def enroll_user(self, uid, temp_id, user_id):
        if self._raise_on_action:
            raise self._raise_on_action
        self.enrolled = (uid, temp_id, user_id)

    def delete_user(self, uid):
        if self._raise_on_action:
            raise self._raise_on_action
        self.deleted_uid = uid

    def disconnect(self):
        self.disconnected = True


def test_trigger_enrollment_success_finds_uid_and_enrolls():
    fake = FakeZK(users=[FakeUser(uid=1, user_id="admin"), FakeUser(uid=7, user_id="003")])
    result = trigger_enrollment(
        "192.168.1.1", 4370, 123456, "003", "fingerprint", zk_factory=lambda ip, port, key: fake
    )
    assert result.ok is True
    assert result.error is None
    assert fake.enrolled == (7, 0, "003")
    assert fake.disconnected is True


def test_trigger_enrollment_unknown_pin_returns_error():
    fake = FakeZK(users=[FakeUser(uid=1, user_id="admin")])
    result = trigger_enrollment(
        "192.168.1.1", 4370, 123456, "999", "fingerprint", zk_factory=lambda ip, port, key: fake
    )
    assert result.ok is False
    assert "chưa có trên thiết bị" in result.error
    assert fake.disconnected is True


def test_trigger_enrollment_connection_error_returns_error():
    fake = FakeZK(raise_on_connect=ConnectionRefusedError())
    result = trigger_enrollment(
        "192.168.1.1", 4370, 123456, "003", "fingerprint", zk_factory=lambda ip, port, key: fake
    )
    assert result.ok is False
    assert "Không kết nối" in result.error


def test_trigger_enrollment_invalid_biometric_type_returns_error():
    fake = FakeZK(users=[FakeUser(uid=7, user_id="003")])
    result = trigger_enrollment(
        "192.168.1.1", 4370, 123456, "003", "card", zk_factory=lambda ip, port, key: fake
    )
    assert result.ok is False
    assert "không hỗ trợ" in result.error


def test_delete_user_success_finds_uid_and_deletes():
    fake = FakeZK(users=[FakeUser(uid=7, user_id="003")])
    result = delete_user("192.168.1.1", 4370, 123456, "003", zk_factory=lambda ip, port, key: fake)
    assert result.ok is True
    assert fake.deleted_uid == 7
    assert fake.disconnected is True


def test_delete_user_unknown_pin_returns_error():
    fake = FakeZK(users=[])
    result = delete_user("192.168.1.1", 4370, 123456, "003", zk_factory=lambda ip, port, key: fake)
    assert result.ok is False
    assert "chưa có trên thiết bị" in result.error
```

- [ ] **Step 3: Chạy test, xác nhận fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_zk_tcp_client.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.zk_tcp_client'`.

- [ ] **Step 4: Viết `zk_tcp_client.py`**

`backend/app/services/zk_tcp_client.py`:
```python
"""Bọc pyzk cho giao thức TCP/SDK ZKTeco (cổng 4370) -- CHỈ dùng cho 2 việc
giao thức ADMS không làm được: kích hoạt đăng ký sinh trắc học từ xa
(STARTENROLL) và xoá nhân viên khỏi máy. Sync nhân viên/sync giờ giữ
nguyên qua ADMS (app.services.device_service.sync_user_to_device/
sync_device_time), KHÔNG dùng module này.

Bối cảnh: STARTENROLL từng được giả định là lệnh ADMS text (xem
docs/decisions.md 2026-07-25) -- test trên máy SenseFace 4A thật
(2026-07-28) xác nhận máy trả Return=-1002 ("Device Not Support") vì
STARTENROLL thực chất là lệnh nhị phân CMD_STARTENROLL thuộc giao thức
TCP/SDK riêng biệt, không phải ADMS. Xem docs/decisions.md (2026-07-28,
[backend, devices]) và docs/superpowers/specs/2026-07-28-zk-tcp-integration-design.md.

2 RỦI RO CHƯA XÁC MINH trên máy thật (xem docs/dev09-tcp-hardware-validation-checklist.md):
1. pyzk's enroll_user() có trả về NGAY sau khi kích hoạt chế độ đăng ký hay
   BLOCK chờ hết chu trình quét (có thể vài chục giây)? Nếu block lâu, hàm
   trigger_enrollment() này sẽ cần chạy trong background thread riêng thay
   vì được await trực tiếp từ asyncio.to_thread trong device_service.py.
2. pyzk lịch sử tập trung vào VÂN TAY (temp_id = finger index 0-9) -- CHƯA
   RÕ pyzk có hỗ trợ kích hoạt đăng ký KHUÔN MẶT qua đúng giao thức TCP/SDK
   cổ điển này không. Nếu không, biometric_type="face" cần trả lỗi rõ ràng
   thay vì âm thầm gọi sai.
"""
from dataclasses import dataclass

from zk import ZK
from zk.exception import ZKErrorConnection, ZKErrorResponse

_SUPPORTED_BIOMETRIC_TYPES = ("fingerprint", "face")


@dataclass
class EnrollResult:
    ok: bool
    error: str | None = None


def _default_zk_factory(ip: str, port: int, comm_key: int) -> ZK:
    return ZK(ip, port=port, timeout=5, password=comm_key, ommit_ping=True)


def _find_uid(conn, device_user_id: str) -> int | None:
    for user in conn.get_users():
        if user.user_id == device_user_id:
            return user.uid
    return None


def trigger_enrollment(
    ip: str, port: int, comm_key: int, device_user_id: str, biometric_type: str, zk_factory=_default_zk_factory
) -> EnrollResult:
    if biometric_type not in _SUPPORTED_BIOMETRIC_TYPES:
        return EnrollResult(ok=False, error=f"Loại sinh trắc học không hỗ trợ: {biometric_type}")

    conn = zk_factory(ip, port, comm_key)
    try:
        conn.connect()
    except (ZKErrorConnection, OSError):
        return EnrollResult(ok=False, error="Không kết nối được thiết bị")

    try:
        uid = _find_uid(conn, device_user_id)
        if uid is None:
            return EnrollResult(ok=False, error="Nhân viên chưa có trên thiết bị, vui lòng Sync NV trước")
        try:
            # temp_id=0: chỉ số ngón tay (finger index) mặc định -- xem rủi ro #2 ở module
            # docstring cho khuôn mặt.
            conn.enroll_user(uid=uid, temp_id=0, user_id=device_user_id)
        except ZKErrorResponse:
            return EnrollResult(ok=False, error="Sai mã số kết nối, kiểm tra lại cấu hình thiết bị")
        return EnrollResult(ok=True)
    finally:
        conn.disconnect()


def delete_user(
    ip: str, port: int, comm_key: int, device_user_id: str, zk_factory=_default_zk_factory
) -> EnrollResult:
    conn = zk_factory(ip, port, comm_key)
    try:
        conn.connect()
    except (ZKErrorConnection, OSError):
        return EnrollResult(ok=False, error="Không kết nối được thiết bị")

    try:
        uid = _find_uid(conn, device_user_id)
        if uid is None:
            return EnrollResult(ok=False, error="Nhân viên chưa có trên thiết bị")
        try:
            conn.delete_user(uid=uid)
        except ZKErrorResponse:
            return EnrollResult(ok=False, error="Sai mã số kết nối, kiểm tra lại cấu hình thiết bị")
        return EnrollResult(ok=True)
    finally:
        conn.disconnect()
```

Nếu Step 1 phát hiện tên exception thật khác `ZKErrorConnection`/`ZKErrorResponse` (kiểm tra `python -c "import zk.exception as e; print(dir(e))"` trong venv) — sửa lại import + `except` cho khớp tên thật, không đoán mò.

- [ ] **Step 5: Chạy lại test, xác nhận pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_zk_tcp_client.py -v`
Expected: PASS toàn bộ 6 test.

- [ ] **Step 6: Commit**

```bash
git add backend/requirements.txt backend/app/services/zk_tcp_client.py backend/tests/test_zk_tcp_client.py
git commit -m "feat: add zk_tcp_client module wrapping pyzk for enroll-trigger + delete-user"
```

---

### Task 4: Wire `zk_tcp_client` vào `device_service.py` + API xoá NV khỏi máy

**[CẬP NHẬT 2026-07-29 sau khi Task 3 xác nhận trên mã nguồn thật của `pyzk==0.9`]** 2 giả định gốc của task này đã được xác nhận SAI khi Task 3 đọc trực tiếp mã nguồn `pyzk`:
1. `enroll_user()` **block đồng bộ suốt chu trình quét vân tay** (tối đa 3 lần, mỗi lần socket timeout 60s — có thể treo tới ~3 phút), KHÔNG trả về ngay sau khi kích hoạt như hy vọng ban đầu.
2. `pyzk` **hoàn toàn không hỗ trợ đăng ký khuôn mặt** — `zk_tcp_client.trigger_enrollment()` giờ từ chối `biometric_type="face"` ngay lập tức (không kết nối máy), khác với thiết kế gốc coi `face` là 1 loại được hỗ trợ ngang hàng `fingerprint`.

Người dùng đã quyết định (2026-07-29): dùng **FastAPI `BackgroundTasks`** để chạy lệnh enroll vân tay ở nền, trả response ngay cho web — đánh đổi: KHÔNG còn báo lỗi đồng bộ rõ ràng ngay lập tức (sai comm_key/mất kết nối chỉ log phía server, xem `_run_enrollment_and_log` bên dưới), đổi lại API không bao giờ treo lâu. Toàn bộ nội dung Task 4 dưới đây đã viết lại theo quyết định này — **không dùng `asyncio.to_thread` + `await` trực tiếp như văn bản gốc nữa**.

Lưu ý: `remove_user_from_device` (xoá NV khỏi máy) KHÔNG đổi — `pyzk`'s `delete_user()` là 1 request-response đơn giản, không có lý do để block lâu như `enroll_user()` (không chờ tương tác vật lý của người dùng), nên vẫn `await` trực tiếp qua `asyncio.to_thread` để giữ khả năng báo lỗi đồng bộ rõ ràng.

**Files:**
- Modify: `backend/app/services/device_service.py`
- Modify: `backend/app/schemas/employee.py`
- Modify: `backend/app/api/employees.py`
- Modify: `backend/tests/test_employees.py` (2 test cũ sẽ fail, cần viết lại)

**Interfaces:**
- Consumes: `zk_tcp_client.trigger_enrollment`/`delete_user` (Task 3), `Device.comm_key` (Task 1).
- Produces: `device_service.start_biometric_enrollment(db, background_tasks, device_id, employee, biometric_type) -> None` (đổi hoàn toàn — chạy nền, không trả `EnrollResult` nữa); `device_service.remove_user_from_device(db, device_id, employee) -> zk_tcp_client.EnrollResult` (giữ nguyên thiết kế gốc — vẫn await trực tiếp); endpoint `POST /api/employees/{id}/remove-from-device` — Task 6 (frontend) dùng.

**Lưu ý quan trọng:** 2 test hiện có `test_enroll_biometric_queues_command_for_fingerprint`/`test_enroll_biometric_queues_command_for_face` (`backend/tests/test_employees.py`) assert `device_commands.command_text == "STARTENROLL PIN=...&BACKUPNUM=..."` — assert này SẼ SAI sau khi đổi implementation (không còn dùng `device_commands` cho lệnh này nữa). Phải sửa lại 2 test này trong task này, không được bỏ qua.

- [ ] **Step 1: Viết test trước (đè + thêm mới trong `test_employees.py`)**

Tìm và **thay thế toàn bộ** 2 hàm test `test_enroll_biometric_queues_command_for_fingerprint` và `test_enroll_biometric_queues_command_for_face` (dòng ~358-408) bằng:
```python
@pytest.mark.asyncio
async def test_enroll_biometric_fires_background_task_and_returns_immediately(client, db_session, monkeypatch):
    calls = []

    def fake_trigger_enrollment(ip, port, comm_key, device_user_id, biometric_type):
        calls.append((ip, port, comm_key, device_user_id, biometric_type))
        from app.services.zk_tcp_client import EnrollResult
        return EnrollResult(ok=True)

    monkeypatch.setattr("app.services.device_service.zk_tcp_client.trigger_enrollment", fake_trigger_enrollment)

    token = await _login_as(client, db_session, "hr-enroll1@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll1@company.com")
    await db_session.execute(text("UPDATE employees SET device_user_id = '1001' WHERE id = :id"), {"id": emp_id})
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, ip_address, port, comm_key, "
             "last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'ENRDEV001', 'tok', '192.168.1.50', 4370, 123456, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": device_id, "biometric_type": "fingerprint"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert "message" in response.json()["data"]
    # httpx's ASGITransport awaits the whole ASGI cycle including BackgroundTasks, so by
    # the time this await returns, the (fake, instant) background call has already run --
    # this assertion is deterministic in tests even though production requests return to
    # the real browser before the background task finishes.
    assert calls == [("192.168.1.50", 4370, 123456, "1001", "fingerprint")]


@pytest.mark.asyncio
async def test_enroll_biometric_rejects_face_before_queuing_background_task(client, db_session, monkeypatch):
    calls = []

    def fake_trigger_enrollment(*args, **kwargs):
        calls.append(args)
        from app.services.zk_tcp_client import EnrollResult
        return EnrollResult(ok=True)

    monkeypatch.setattr("app.services.device_service.zk_tcp_client.trigger_enrollment", fake_trigger_enrollment)

    token = await _login_as(client, db_session, "hr-enroll2@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll2@company.com")
    await db_session.execute(text("UPDATE employees SET device_user_id = '1002' WHERE id = :id"), {"id": emp_id})
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, ip_address, port, comm_key, "
             "last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'ENRDEV002', 'tok', '192.168.1.51', 4370, 0, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": device_id, "biometric_type": "face"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "BIOMETRIC_TYPE_NOT_SUPPORTED"
    assert calls == []  # never reached the background task -- rejected synchronously first
```

Giữ nguyên các test còn lại trong file (`test_enroll_biometric_rejects_employee_without_device_user_id`, `test_enroll_biometric_rejects_unknown_device`) — không đổi, vẫn phải pass (chúng test các lỗi đồng bộ trước khi background task được queue, hành vi đó không đổi).

Thêm test mới cho endpoint xoá NV khỏi máy, đặt ngay sau các test enroll:
```python
@pytest.mark.asyncio
async def test_remove_from_device_success(client, db_session, monkeypatch):
    calls = []

    def fake_delete_user(ip, port, comm_key, device_user_id, zk_factory=None):
        calls.append((ip, port, comm_key, device_user_id))
        from app.services.zk_tcp_client import EnrollResult
        return EnrollResult(ok=True)

    monkeypatch.setattr("app.services.device_service.zk_tcp_client.delete_user", fake_delete_user)

    token = await _login_as(client, db_session, "hr-remove1@company.com")
    emp_id = await _insert_employee(db_session, "target-remove1@company.com")
    await db_session.execute(text("UPDATE employees SET device_user_id = '2001' WHERE id = :id"), {"id": emp_id})
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, ip_address, port, comm_key, "
             "last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'RMDEV001', 'tok', '192.168.1.60', 4370, 0, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/remove-from-device",
        json={"device_id": device_id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert calls == [("192.168.1.60", 4370, 0, "2001")]


@pytest.mark.asyncio
async def test_remove_from_device_rejects_employee_without_device_user_id(client, db_session):
    token = await _login_as(client, db_session, "hr-remove2@company.com")
    emp_id = await _insert_employee(db_session, "target-remove2@company.com")
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, port, comm_key, "
             "last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'RMDEV002', 'tok', 4370, 0, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/remove-from-device",
        json={"device_id": device_id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "NO_DEVICE_USER_ID"
```

- [ ] **Step 2: Chạy test, xác nhận fail đúng cách**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employees.py -v -k "enroll_biometric or remove_from_device"`
Expected: các test enroll cũ (giờ đã thay nội dung) FAIL vì implementation vẫn đang gọi `enqueue_command`; test remove-from-device FAIL vì chưa có endpoint/hàm.

- [ ] **Step 3: Sửa `device_service.py`**

Thêm import ở đầu file:
```python
import logging

from fastapi import BackgroundTasks

from app.services import zk_tcp_client
```
(import module `zk_tcp_client`, KHÔNG import trực tiếp 2 hàm, để `monkeypatch.setattr("app.services.device_service.zk_tcp_client.trigger_enrollment", ...)` trong test hoạt động đúng)

Thêm 1 dòng ngay dưới các import, trước hàm đầu tiên:
```python
logger = logging.getLogger(__name__)
```

Xoá hoàn toàn `BIOMETRIC_BACKUPNUM` và thay `start_biometric_enrollment()` bằng (LƯU Ý: khác hẳn thiết kế `await asyncio.to_thread` trực tiếp — đây là bản đã cập nhật theo quyết định BackgroundTasks):
```python
def _run_enrollment_and_log(ip: str, port: int, comm_key: int, device_user_id: str, biometric_type: str) -> None:
    """Chạy ở background task (sau khi response đã trả về cho web) -- enroll_user() của
    pyzk block đồng bộ suốt chu trình quét (tới ~3 phút, xác nhận qua đọc mã nguồn pyzk
    ở Task 3), nên không thể await trực tiếp trong request handler. Kết quả thật của việc
    đăng ký (thành công hay không) không trả về được cho web nữa -- chỉ log phía server.
    Tín hiệu thành công thật sự là employees.fingerprint_enrolled_at được set qua kênh
    ADMS FP push riêng (_handle_biometric_enrollment_push trong webhook.py), độc lập với
    lệnh TCP này."""
    result = zk_tcp_client.trigger_enrollment(ip, port, comm_key, device_user_id, biometric_type)
    if not result.ok:
        logger.error(
            "Biometric enrollment trigger failed for device_user_id=%s (%s): %s",
            device_user_id, biometric_type, result.error,
        )


async def start_biometric_enrollment(
    db: AsyncSession, background_tasks: BackgroundTasks, device_id: str, employee: Employee, biometric_type: str
) -> None:
    if not employee.device_user_id:
        raise AppError(400, "NO_DEVICE_USER_ID", "Nhân viên chưa có Mã nhân viên (Device User ID)")
    if biometric_type != "fingerprint":
        # pyzk (thư viện TCP/SDK đang dùng) không hỗ trợ enroll khuôn mặt -- xác nhận qua
        # đọc mã nguồn pyzk ở Task 3, không phải giả định. Từ chối ngay, đồng bộ, TRƯỚC khi
        # queue background task -- không có lý do gì để chạy nền một việc chắc chắn thất bại.
        raise AppError(400, "BIOMETRIC_TYPE_NOT_SUPPORTED", "Loại sinh trắc học này chưa được hỗ trợ kích hoạt từ xa")
    device = await get_device_or_404(db, device_id)
    if not device.ip_address:
        raise AppError(400, "NO_IP_ADDRESS", "Thiết bị chưa có địa chỉ IP")
    background_tasks.add_task(
        _run_enrollment_and_log,
        str(device.ip_address), device.port, device.comm_key, employee.device_user_id, biometric_type,
    )


async def remove_user_from_device(
    db: AsyncSession, device_id: str, employee: Employee
) -> zk_tcp_client.EnrollResult:
    if not employee.device_user_id:
        raise AppError(400, "NO_DEVICE_USER_ID", "Nhân viên chưa có Mã nhân viên (Device User ID)")
    device = await get_device_or_404(db, device_id)
    if not device.ip_address:
        raise AppError(400, "NO_IP_ADDRESS", "Thiết bị chưa có địa chỉ IP")
    result = await asyncio.to_thread(
        zk_tcp_client.delete_user,
        str(device.ip_address), device.port, device.comm_key, employee.device_user_id,
    )
    if not result.ok:
        raise AppError(502, "REMOVE_FAILED", result.error)
    return result
```

Đặt các hàm này ở đúng vị trí `start_biometric_enrollment` cũ đang đứng (giữa `sync_all_users_to_device` và phần còn lại) — xoá code cũ hoàn toàn, không giữ lại đường ADMS cho riêng lệnh này.

- [ ] **Step 4: Thêm schema + endpoint xoá NV khỏi máy + sửa endpoint enroll để truyền `BackgroundTasks`**

`backend/app/schemas/employee.py` — thêm class mới ngay dưới `BiometricEnrollmentRequest`:
```python
class DeviceRemovalRequest(BaseModel):
    device_id: str
```

`backend/app/api/employees.py` — thêm import `BackgroundTasks` từ `fastapi` và `DeviceRemovalRequest`. Sửa `enroll_biometric` để nhận `background_tasks: BackgroundTasks` (FastAPI tự inject, không cần `Depends`) và truyền xuống service; message đổi vì giờ là fire-and-forget:
```python
@router.post("/{employee_id}/enroll-biometric")
async def enroll_biometric(
    employee_id: str,
    payload: BiometricEnrollmentRequest,
    background_tasks: BackgroundTasks,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    employee = await employee_service.get_employee_or_404(db, employee_id)
    await device_service.start_biometric_enrollment(
        db, background_tasks, payload.device_id, employee, payload.biometric_type
    )
    return success_response({"message": "Đã gửi lệnh xuống thiết bị — yêu cầu nhân viên tới thiết bị để hoàn tất đăng ký vân tay"})


@router.post("/{employee_id}/remove-from-device")
async def remove_from_device(
    employee_id: str,
    payload: DeviceRemovalRequest,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    employee = await employee_service.get_employee_or_404(db, employee_id)
    await device_service.get_device_or_404(db, payload.device_id)
    await device_service.remove_user_from_device(db, payload.device_id, employee)
    return success_response({"message": "Đã xoá nhân viên khỏi thiết bị"})
```

- [ ] **Step 5: Chạy lại toàn bộ test file, xác nhận pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employees.py -v`
Expected: PASS toàn bộ (bao gồm mọi test khác trong file không liên quan tới thay đổi này).

- [ ] **Step 6: Chạy toàn bộ backend test suite, xác nhận không regress**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest -v --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record`
Expected: PASS toàn bộ (test `test_e2e_smoke.py` này bị deselect theo convention đã thiết lập — flaky sẵn có của môi trường, không liên quan tới bất kỳ thay đổi nào trong repo).

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/device_service.py backend/app/schemas/employee.py backend/app/api/employees.py backend/tests/test_employees.py
git commit -m "feat: switch enroll-trigger to TCP/pyzk (background task), add remove-from-device endpoint"
```

---

### Task 5: Frontend — sửa thiết bị (comm_key)

**Files:**
- Modify: `frontend/src/api/devices.js`
- Modify: `frontend/src/pages/Devices.jsx`

**Interfaces:**
- Consumes: `PATCH /api/devices/{id}` (Task 2), `DeviceOut.comm_key` field.

- [ ] **Step 1: Thêm `updateDevice` vào API client**

`frontend/src/api/devices.js` — thêm hàm mới:
```javascript
export async function updateDevice(id, payload) {
  const { data } = await api.patch(`/api/devices/${id}`, payload);
  return data.data;
}
```

- [ ] **Step 2: Sửa `Devices.jsx` — thêm state sửa + nút "Sửa" + field comm_key**

`frontend/src/pages/Devices.jsx`:

Sửa import (dòng 13):
```javascript
import { createDevice, updateDevice, pingDevice, syncDeviceTime, syncDeviceUsers, getDeviceEvents, createKioskToken } from '../api/devices';
```

Sửa `EMPTY_DEVICE` (dòng 17):
```javascript
const EMPTY_DEVICE = { name: '', serial_number: '', office_id: '', ip_address: '', port: 4370, comm_key: 0 };
```

Trong `DeviceListPanel`, thêm state `editingId` ngay dưới `const [form, setForm] = useState(EMPTY_DEVICE);`:
```javascript
  const [editingId, setEditingId] = useState(null);
```

Sửa hàm `submit()`:
```javascript
  async function submit() {
    setSaveError('');
    try {
      if (editingId) {
        await updateDevice(editingId, form);
      } else {
        await createDevice(form);
      }
      setOpen(false);
      setEditingId(null);
      setForm(EMPTY_DEVICE);
      refetch();
    } catch (err) {
      setSaveError(err.response?.data?.error?.message || 'Không lưu được thiết bị');
    }
  }

  function openCreate() {
    setEditingId(null);
    setForm(EMPTY_DEVICE);
    setSaveError('');
    setOpen(true);
  }

  function openEdit(device) {
    setEditingId(device.id);
    setForm({
      name: device.name,
      serial_number: device.serial_number,
      office_id: device.office?.id || '',
      ip_address: device.ip_address || '',
      port: device.port,
      comm_key: device.comm_key,
    });
    setSaveError('');
    setOpen(true);
  }
```

Sửa nút "+ Thêm thiết bị" (dòng 76) để gọi `openCreate` thay vì mở trực tiếp:
```javascript
        {currentRole === 'DIRECTOR' && <Button variant="primary" onClick={openCreate}>+ Thêm thiết bị</Button>}
```

Thêm nút "Sửa" vào cột Thao tác (trong mảng actions, trước nút "Ping"), chỉ hiện với DIRECTOR:
```javascript
              <div className="flex gap-1.5">
                {currentRole === 'DIRECTOR' && (
                  <button type="button" onClick={() => openEdit(d)} className="px-2.5 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">Sửa</button>
                )}
                <button type="button" onClick={() => handlePing(d.id)} className="px-2.5 py-1.5 bg-surface-sunken text-ink-600 rounded-md text-xs font-semibold">Ping</button>
```

Sửa Modal (title động theo `editingId`, thêm field comm_key):
```javascript
      <Modal
        open={open}
        title={editingId ? 'Sửa thiết bị' : 'Thêm thiết bị'}
        onClose={() => { setOpen(false); setEditingId(null); }}
        footer={
          <>
            <Button variant="secondary" onClick={() => { setOpen(false); setEditingId(null); }}>Huỷ</Button>
            <Button variant="primary" onClick={submit}>Lưu</Button>
          </>
        }
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          <Input label="Tên thiết bị" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <Input label="Serial number" value={form.serial_number} onChange={(e) => setForm({ ...form, serial_number: e.target.value })} disabled={!!editingId} />
          <Select label="Cơ sở" value={form.office_id} onChange={(e) => setForm({ ...form, office_id: e.target.value })} options={[{ value: '', label: '—' }, ...offices.map((o) => ({ value: o.id, label: o.name }))]} />
          <Input label="Địa chỉ IP" value={form.ip_address} onChange={(e) => setForm({ ...form, ip_address: e.target.value })} />
          <Input label="Port" type="number" value={form.port} onChange={(e) => setForm({ ...form, port: Number(e.target.value) })} />
          <Input label="Mã số kết nối" type="number" value={form.comm_key} onChange={(e) => setForm({ ...form, comm_key: Number(e.target.value) })} />
        </div>
        {saveError && <div className="text-[13px] text-danger mt-3">{saveError}</div>}
      </Modal>
```

Ghi chú: `serial_number` disable khi sửa vì `PATCH /api/devices/{id}` (Task 2) không nhận field này — tránh người dùng tưởng sửa được nhưng thực ra bị bỏ qua.

- [ ] **Step 3: Chạy dev server, kiểm tra thủ công**

Run: `cd frontend && npm run dev`, mở `/devices`, bấm "Sửa" trên 1 dòng thiết bị, đổi "Mã số kết nối", Lưu — xác nhận giá trị mới hiện lại đúng trong bảng (cần thêm cột `comm_key` vào bảng hiển thị nếu muốn kiểm tra trực quan, hoặc kiểm tra qua Network tab response của `GET /api/devices`).

- [ ] **Step 4: Commit**

```bash
git add frontend/src/api/devices.js frontend/src/pages/Devices.jsx
git commit -m "feat: add edit device modal (comm_key field) to Devices page"
```

---

### Task 6: Frontend — xoá nhân viên khỏi thiết bị

**Files:**
- Modify: `frontend/src/api/employees.js`
- Modify: `frontend/src/pages/Employees.jsx`

**Interfaces:**
- Consumes: `POST /api/employees/{id}/remove-from-device` (Task 4).

- [ ] **Step 1: Thêm `removeFromDevice` vào API client**

`frontend/src/api/employees.js` — thêm hàm mới ngay sau `enrollBiometric`:
```javascript
export async function removeFromDevice(id, payload) {
  const { data } = await api.post(`/api/employees/${id}/remove-from-device`, payload);
  return data.data;
}
```

- [ ] **Step 2: Sửa `Employees.jsx` — thêm state + nút + modal**

Sửa import (dòng 14):
```javascript
import { createEmployee, updateEmployee, deleteEmployee, resetEmployeePassword, uploadEmployeePhoto, importEmployees, enrollBiometric, removeFromDevice } from '../api/employees';
```

Thêm state ngay sau `enrollMessage` (dòng 63):
```javascript
  const [removeEmp, setRemoveEmp] = useState(null);
  const [removeDeviceId, setRemoveDeviceId] = useState('');
  const [removeError, setRemoveError] = useState('');
  const [removeMessage, setRemoveMessage] = useState('');
```

Thêm hàm ngay sau `submitEnroll()` (dòng 211):
```javascript
  function openRemove(emp) {
    setRemoveEmp(emp);
    setRemoveDeviceId('');
    setRemoveError('');
    setRemoveMessage('');
  }

  function closeRemove() {
    setRemoveEmp(null);
  }

  async function submitRemove() {
    setRemoveError('');
    try {
      const result = await removeFromDevice(removeEmp.id, { device_id: removeDeviceId });
      setRemoveMessage(result.message);
    } catch (err) {
      setRemoveError(err.response?.data?.error?.message || 'Không xoá được khỏi thiết bị');
    }
  }
```

Thêm nút "Xoá khỏi thiết bị" trong cột Thao tác, ngay sau nút "Đăng ký sinh trắc học" (dòng 322-324):
```javascript
                {e.device_user_id && (
                  <button type="button" onClick={() => openEnroll(e)} className="px-3 py-1.5 bg-primary-tint text-primary rounded-md text-xs font-semibold">Đăng ký sinh trắc học</button>
                )}
                {e.device_user_id && (
                  <button type="button" onClick={() => openRemove(e)} className="px-3 py-1.5 bg-danger-tint text-danger rounded-md text-xs font-semibold">Xoá khỏi thiết bị</button>
                )}
```

Thêm Modal mới, ngay sau Modal "Đăng ký sinh trắc học" (sau dòng 519):
```javascript
      <Modal
        open={!!removeEmp}
        title={removeEmp ? `Xoá khỏi thiết bị — ${removeEmp.full_name}` : ''}
        onClose={closeRemove}
        footer={
          removeMessage ? (
            <Button variant="secondary" onClick={closeRemove}>Đóng</Button>
          ) : (
            <>
              <Button variant="secondary" onClick={closeRemove}>Huỷ</Button>
              <Button variant="primary" onClick={submitRemove} disabled={!removeDeviceId}>Xác nhận xoá</Button>
            </>
          )
        }
      >
        {removeMessage ? (
          <div className="text-sm text-success">{removeMessage}</div>
        ) : (
          <div className="flex flex-col gap-3.5">
            <Select
              label="Thiết bị"
              value={removeDeviceId}
              onChange={(e) => setRemoveDeviceId(e.target.value)}
              options={[{ value: '', label: '— Chọn thiết bị —' }, ...devices.map((d) => ({ value: d.id, label: d.name }))]}
            />
            {removeError && <div className="text-sm text-danger">{removeError}</div>}
          </div>
        )}
      </Modal>
```

- [ ] **Step 3: Chạy dev server, kiểm tra thủ công**

Run: `cd frontend && npm run dev`, mở `/employees`, xác nhận nút "Xoá khỏi thiết bị" hiện đúng (chỉ với NV có Mã nhân viên), mở modal, chọn thiết bị, xác nhận — kiểm tra Network tab thấy đúng `POST /api/employees/{id}/remove-from-device`.

- [ ] **Step 4: Commit**

```bash
git add frontend/src/api/employees.js frontend/src/pages/Employees.jsx
git commit -m "feat: add remove-from-device button/modal to Employees page"
```

---

### Task 7: Checklist test trên máy ZKTeco thật

**Files:**
- Create: `docs/dev09-tcp-hardware-validation-checklist.md`

- [ ] **Step 1: Viết checklist**

`docs/dev09-tcp-hardware-validation-checklist.md`:
```markdown
# Checklist test tích hợp TCP/SDK (pyzk) trên máy ZKTeco SenseFace 4A thật

**Mục đích:** Task 3-4 của `docs/superpowers/plans/2026-07-28-zk-tcp-integration.md` đã code xong
(unit test dùng fake `zk_factory`, chưa test với máy thật) -- file này là checklist để tự test lại
khi có máy thật, không phải tài liệu thiết kế. Đọc
`docs/superpowers/specs/2026-07-28-zk-tcp-integration-design.md` nếu cần hiểu lại thiết kế.

**Trạng thái sau khi test xong**: cập nhật `docs/decisions.md` -- dù kết quả đúng hay sai so với
giả định ban đầu (đặc biệt 2 rủi ro đã ghi trong `zk_tcp_client.py`'s module docstring), đều cần
ghi lại.

## 0. Chuẩn bị

- [ ] Chạy migration `0009_device_comm_key` vào đúng DB mà app thật đang dùng (Docker Postgres,
      không phải host Postgres -- xem ghi chú trong `docs/decisions.md` phiên 2026-07-28 về 2
      database khác nhau).
- [ ] Trên máy: xác nhận "Mã số kết nối" ở màn Kết nối PC đúng giá trị đã cấu hình (VD `123456`).
- [ ] Trên web (Thiết bị → Sửa): nhập đúng "Mã số kết nối" khớp với máy, IP hiện tại của máy.
- [ ] Chọn 1 nhân viên đã có `device_user_id` VÀ đã hiện trên máy (đã Sync NV thành công).

## 1. Test kích hoạt đăng ký vân tay (enroll trigger)

**[CẬP NHẬT 2026-07-29]** Task 3 đã xác nhận qua đọc mã nguồn `pyzk` thật: `enroll_user()` block
đồng bộ suốt chu trình quét (tới ~3 phút) -- rủi ro #1 đã CONFIRMED, không còn là nghi vấn. Task 4
đã xử lý bằng FastAPI `BackgroundTasks` (chạy nền, web trả về ngay, không còn báo lỗi đồng bộ tức
thì -- chỉ log phía server nếu enroll thất bại). Checklist dưới đây cập nhật theo đúng hành vi mới.

- [ ] Trang Nhân viên → nhân viên test → "Đăng ký sinh trắc học" → Vân tay → chọn thiết bị →
      Gửi lệnh.
- [ ] **Quan sát**: web phải trả về NGAY (vài trăm ms, không chờ máy) với thông báo "Đã gửi lệnh
      xuống thiết bị...". Nếu request bị treo lâu -- có gì đó sai với việc dùng `BackgroundTasks`,
      cần xem lại `start_biometric_enrollment()`.
- [ ] Vài giây sau (máy poll heartbeat), màn hình máy có tự chuyển sang chế độ đăng ký vân tay cho
      đúng nhân viên đó không?
  - Nếu KHÔNG: xem log server (`_run_enrollment_and_log` ghi log lỗi ở mức `logger.error`) --
    đối chiếu với 3 nhánh lỗi đã code trong `zk_tcp_client.py`
    (`Không kết nối được thiết bị` / `Nhân viên chưa có trên thiết bị` / `Sai mã số kết nối`) --
    nếu máy trả lỗi khác không khớp nhánh nào, cần thêm xử lý.
- [ ] Nếu vào đúng chế độ đăng ký: quét vân tay theo hướng dẫn trên máy. Xác nhận
      `employees.fingerprint_enrolled_at` được set đúng (kênh ADMS FP push, không đổi từ
      trước, chỉ xác nhận vẫn hoạt động cùng luồng mới).

## 2. Đăng ký khuôn mặt -- đã xác nhận KHÔNG khả thi, không cần test trên máy

**[CẬP NHẬT 2026-07-29]** Task 3 đã đọc trực tiếp mã nguồn `pyzk==0.9` và xác nhận thư viện này
**không có bất kỳ API enroll khuôn mặt nào** (chỉ có `get_face_version()`/`get_face_fun_on()` --
các hàm truy vấn phiên bản/trạng thái, không phải enroll). `start_biometric_enrollment()` giờ từ
chối `biometric_type="face"` ngay tại tầng service (đồng bộ, trước khi chạm tới máy) với lỗi
`BIOMETRIC_TYPE_NOT_SUPPORTED`. Không còn gì để test trên máy thật cho mục này -- chỉ cần xác nhận
nhanh: chọn "Khuôn mặt" trên web → phải nhận lỗi rõ ràng ngay (400, không phải treo/500).

## 3. Test xoá nhân viên khỏi thiết bị

- [ ] Trang Nhân viên → nhân viên test (đã có trên máy) → "Xoá khỏi thiết bị" → chọn thiết bị →
      Xác nhận xoá.
- [ ] Kiểm tra trên máy: nhân viên đó còn trong danh sách "Tất cả người sử dụng" không? Phải KHÔNG
      còn.
- [ ] Thử chấm công lại bằng vân tay/khuôn mặt cũ của nhân viên đó tại máy -- phải KHÔNG chấm
      công được nữa (hoặc máy báo không tìm thấy user).

## 4. Test lỗi (nhanh, không cần thao tác nhiều trên máy)

- [ ] Sai "Mã số kết nối" trên web (khác giá trị thật trên máy) → gọi enroll/remove → xác nhận
      web trả lỗi rõ ràng, không phải lỗi 500 khó hiểu.
- [ ] Rút mạng máy → gọi enroll/remove → xác nhận trả lỗi "Không kết nối được thiết bị" trong
      thời gian hợp lý (không treo vô hạn).

## 5. Sau khi test xong

Cập nhật `docs/decisions.md` theo đúng format `[YYYY-MM-DD] [backend, devices] Gap: ... → Decision: ...`
-- ghi rõ 2 rủi ro (block time của `enroll_user`, hỗ trợ khuôn mặt) đúng hay sai so với giả định,
và mọi chỗ đã sửa nếu có.
```

- [ ] **Step 2: Commit**

```bash
git add docs/dev09-tcp-hardware-validation-checklist.md
git commit -m "docs: add hardware validation checklist for TCP/pyzk integration"
```

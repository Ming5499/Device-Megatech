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

2 RỦI RO đã được KIỂM CHỨNG bằng cách đọc source thật của pyzk==0.9
(.venv312/Lib/site-packages/zk/base.py) -- CHƯA test trên máy thật, xem
docs/dev09-tcp-hardware-validation-checklist.md để xác nhận lại khi có
điều kiện chạm máy:
1. enroll_user() BLOCK cho tới khi hết chu trình quét hoặc timeout, KHÔNG
   trả về ngay sau khi kích hoạt chế độ đăng ký. Cụ thể: sau khi gửi
   CMD_STARTENROLL, nó set socket timeout 60s rồi lặp tối đa 3 lần đợi sự
   kiện quét (mỗi lần là một lệnh sock.recv() blocking) -- tổng thời gian
   có thể treo tới hàng chục giây. Do đó trigger_enrollment() PHẢI được
   Task 4 chạy trong background thread/executor riêng ở device_service.py,
   không được gọi trực tiếp trong luồng xử lý request (sẽ treo request).
2. pyzk 0.9 KHÔNG có cách nào kích hoạt đăng ký KHUÔN MẶT qua giao thức
   TCP/SDK cổ điển này -- enroll_user()/CMD_STARTENROLL chỉ hỗ trợ vân tay
   (temp_id 0-9 = chỉ số ngón tay). Hai hàm liên quan "face" duy nhất
   trong thư viện (get_face_version, get_face_fun_on) chỉ TRUY VẤN khả
   năng/phiên bản nhận diện khuôn mặt của máy, không phải để bắt đầu đăng
   ký. Vì vậy biometric_type="face" bị từ chối tường minh (không nằm
   trong _SUPPORTED_BIOMETRIC_TYPES) thay vì âm thầm gọi enroll_user() sai
   cách với temp_id vô nghĩa.

Ghi chú bổ sung (whole-branch review 2026-07-29, xem docs/decisions.md): rủi ro
#1 ở trên có nghĩa enroll_user() có thể ném ZKNetworkError/OSError bất kỳ lúc
nào trong lúc chờ quét (mất mạng, hết 3 lần thử) -- KHÔNG chỉ ZKErrorResponse
-- nên trigger_enrollment()/delete_user() bắt (ZKError, OSError) rộng quanh
mọi lệnh sau khi connect() thành công, không chỉ ZKErrorResponse. enroll_user()
cũng trả về bool (True/False) báo hiệu máy có xác nhận đăng ký thành công hay
không (không phải None/không có nghĩa) -- trigger_enrollment() phải đọc giá trị
này, không được coi enroll_user() không ném lỗi là đủ để báo ok=True. Cuối
cùng, disconnect() ở finally tự nó có thể ném ZKErrorResponse ("can't
disconnect") -- lỗi này không được che mất EnrollResult thật đã tính được ở
trên, nên được nuốt (try/except Exception: pass) sau khi đã có kết quả.
"""
from dataclasses import dataclass

from zk import ZK
from zk.exception import ZKError, ZKErrorConnection, ZKErrorResponse, ZKNetworkError

# CHỈ "fingerprint" -- xem rủi ro #2 ở docstring module: pyzk không có cách
# kích hoạt đăng ký khuôn mặt qua giao thức TCP/SDK này.
_SUPPORTED_BIOMETRIC_TYPES = ("fingerprint",)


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


def _connect(conn) -> EnrollResult | None:
    """Kết nối tới thiết bị. Trả None nếu thành công, EnrollResult lỗi nếu thất bại.

    Dựa theo source thật của pyzk==0.9 (zk/base.py, hàm connect()):
    - ZKErrorResponse được ném khi comm key sai (thiết bị trả CMD_ACK_UNAUTH
      -> "Unauthenticated") hoặc handshake bất thường khác.
    - ZKNetworkError được ném khi ping thất bại hoặc có lỗi socket lúc
      gửi/nhận gói CMD_CONNECT (thiết bị không phản hồi, timeout, mạng lỗi).
    ZKErrorConnection thực chất là guard nội bộ của pyzk (dùng lệnh trên kết
    nối chưa mở), gần như không được ném trực tiếp từ connect() -- vẫn bắt
    phòng hờ chung nhóm với ZKNetworkError/OSError cho an toàn.
    """
    try:
        conn.connect()
    except ZKErrorResponse:
        return EnrollResult(ok=False, error="Sai mã số kết nối, kiểm tra lại cấu hình thiết bị")
    except (ZKNetworkError, ZKErrorConnection, OSError):
        return EnrollResult(ok=False, error="Không kết nối được thiết bị")
    return None


def trigger_enrollment(
    ip: str, port: int, comm_key: int, device_user_id: str, biometric_type: str, zk_factory=_default_zk_factory
) -> EnrollResult:
    if biometric_type not in _SUPPORTED_BIOMETRIC_TYPES:
        return EnrollResult(ok=False, error=f"Loại sinh trắc học không hỗ trợ: {biometric_type}")

    conn = zk_factory(ip, port, comm_key)
    connect_error = _connect(conn)
    if connect_error is not None:
        return connect_error

    try:
        uid = _find_uid(conn, device_user_id)
    except (ZKError, OSError):
        return EnrollResult(ok=False, error="Không kết nối được thiết bị")
    try:
        if uid is None:
            return EnrollResult(ok=False, error="Nhân viên chưa có trên thiết bị, vui lòng Sync NV trước")
        try:
            # temp_id=0: chỉ số ngón tay (finger index) mặc định -- chỉ nhánh
            # vân tay tới được đây, "face" đã bị chặn ở kiểm tra phía trên.
            done = conn.enroll_user(uid=uid, temp_id=0, user_id=device_user_id)
        except (ZKError, OSError):
            return EnrollResult(
                ok=False, error="Mất kết nối hoặc hết thời gian chờ trong lúc đăng ký sinh trắc học"
            )
        if not done:
            return EnrollResult(
                ok=False, error="Đăng ký không thành công (hết thời gian chờ hoặc quét lỗi) -- thử lại"
            )
        return EnrollResult(ok=True)
    finally:
        try:
            conn.disconnect()
        except Exception:
            pass


def delete_user(
    ip: str, port: int, comm_key: int, device_user_id: str, zk_factory=_default_zk_factory
) -> EnrollResult:
    conn = zk_factory(ip, port, comm_key)
    connect_error = _connect(conn)
    if connect_error is not None:
        return connect_error

    try:
        uid = _find_uid(conn, device_user_id)
    except (ZKError, OSError):
        return EnrollResult(ok=False, error="Không kết nối được thiết bị")
    try:
        if uid is None:
            return EnrollResult(ok=False, error="Nhân viên chưa có trên thiết bị")
        try:
            conn.delete_user(uid=uid)
        except (ZKError, OSError):
            return EnrollResult(ok=False, error="Thiết bị từ chối yêu cầu xoá nhân viên")
        return EnrollResult(ok=True)
    finally:
        try:
            conn.disconnect()
        except Exception:
            pass

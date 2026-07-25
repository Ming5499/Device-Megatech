

## 2. Chức năng 1 — Chấm công tại văn phòng qua máy ZKTeco (`zkteco_attendance`)

Máy chấm công (vân tay/khuôn mặt SenseFace, F-series, K-series...) **tự đẩy dữ liệu lên server** (server không polling máy). Module hỗ trợ song song 2 giao thức:

### 2.1. ADMS (giao thức tiêu chuẩn — `controllers/adms.py`)
- `GET /iclock/cdata` — máy handshake, server trả config (`ATTLOGStamp`, `TransInterval`, `TimeZone=7`...).
- `POST /iclock/cdata?table=ATTLOG` — máy đẩy log dạng text, mỗi dòng tab-separated: `PIN\tYYYY-MM-DD HH:MM:SS\tStatus\t...`.
- `GET /iclock/getrequest`, `POST /iclock/devicecmd` — kênh lệnh 2 chiều (hiện chỉ trả `OK`, chưa gửi lệnh thực).

### 2.2. Push+ (JSON — thiết bị SenseFace 4N+, `controllers/push.py`)
- `POST /push/att` — JSON `{sn, table, records:[{pin, time, status}]}`.
- `POST /push/device`, `/push/conf`, `/push/log`, `/push/attphoto`... — heartbeat/misc, đều trả `{"ret":"ok"}`.

### 2.3. Xử lý log → chấm công (`models/zkteco_attendance_log.py`)
Cả 2 controller đều: tự tạo `zkteco.device` nếu SN lạ (`_get_or_create_device`), chống trùng lặp theo `(device_id, pin, punch_time)`, rồi tạo `zkteco.attendance.log` (trạng thái `new`) và gọi `_process_attendance()`.

**Logic ghép check-in/check-out KHÔNG dùng `punch_type` máy gửi lên** — tự suy luận theo nguyên tắc "đang mở ca hay không":
- Có chấm công đang mở (`check_out=False`) trong vòng 24h → punch này là **check-out**; nếu cách check-in < 1 phút → coi là quét trùng, đánh dấu `ignored`.
- Không có ca mở → punch này là **check-in**; nếu trùng check-in khác trong vòng 1 phút → `ignored`.
- Khớp nhân viên qua `hr.employee.zkteco_pin` (field PIN riêng, khai báo ở `models/hr_employee.py`).

Log không khớp PIN nào → `state='error'`, xem lại được trong menu **ZKTeco > Log chấm công**, có nút **"Xử lý lại"** (`action_reprocess`).

### 2.4. Liên kết với `field_attendance`
`field_attendance`'s `hr.attendance.create()` override tự động set `check_mode='office'` **nếu** `vals` có `zkteco_device_id` (field do chính module `zkteco_attendance` khai báo trên `hr.attendance`) — đây là cách 2 module custom "bắt tay" nhau dù không phụ thuộc trực tiếp (`zkteco_attendance` không nằm trong `depends` của `field_attendance`; code check bằng `'zkteco_device_id' in self._fields`, tức là **an toàn cả khi cài field_attendance mà không cài zkteco_attendance**).

### 2.5. ⚠️ Vấn đề bảo mật/chất lượng phát hiện được
1. **Field `token` trên `zkteco.device` (dùng để "xác thực máy") không hề được kiểm tra ở đâu cả** trong `adms.py` lẫn `push.py`. Về mặt kỹ thuật, bất kỳ ai gửi đúng request tới `/iclock/cdata` hay `/push/att` với SN bất kỳ đều ghi được log — token hiện chỉ mang tính trang trí trên UI.
2. Tất cả endpoint đều `auth='none'` (bắt buộc vì máy không login được) và **tự động tạo `zkteco.device` mới** với bất kỳ SN nào gửi tới — vì server này expose ra IP public (`103.37.60.195:8069`, thấy trong hướng dẫn cấu hình máy ở form view), về lý thuyết ai cũng POST rác được vào `zkteco.attendance.log`/`zkteco.device`.
3. **Trùng `record id`**: `views/hr_employee_views.xml` và `views/res_config_settings_views.xml` cùng khai báo `id="hr_employee_view_form_zkteco"` (cùng inherit `hr.view_employee_form`, xpath khác nhau) — record load sau (theo thứ tự trong `__manifest__.py`) sẽ đè `name`/`arch` của record trước. File `res_config_settings_views.xml` thực chất không chứa Settings gì cả, chỉ là bản trùng tên nhầm.


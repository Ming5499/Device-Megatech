**HARDWARE INTEGRATION SPECIFICATION**

**ZKTeco SenseFace 4A - Fuwa AMS Integration**

| **Tài liệu:**  | Hardware Integration Specification   |
| -------------- | ------------------------------------ |
| **Phiên bản:** | v1.0                                 |
| **Ngày tạo:**  | 07/2026                              |
| **Tác giả:**   | Nguyễn Phan Anh Minh - PM & Dev Lead |
| **Thiết bị:**  | ZKTeco SenseFace 4A                  |
| **Hệ thống:**  | Fuwa Attendance Management System    |
| **Protocol:**  | ADMS / ZKTeco Push SDK               |

Tài liệu này mô tả chi tiết kỹ thuật tích hợp giữa Fuwa AMS và thiết bị chấm công ZKTeco SenseFace 4A. Tác giả đã có kinh nghiệm thực tế tích hợp ZKTeco với hệ thống Odoo trước đây. Tài liệu này được viết để làm reference chính xác cho implementation.

Đà Nẵng, tháng 7 năm 2026

# **1\. THÔNG TIN THIẾT BỊ**

## **1.1. ZKTeco SenseFace 4A - Thông số kỹ thuật**

| **Thông số**              | **Giá trị**                                                      |
| ------------------------- | ---------------------------------------------------------------- |
| **Model**                 | ZKTeco SenseFace 4A                                              |
| **Phương thức nhận dạng** | Face Recognition (AI) + Fingerprint + Password + Card (RFID)     |
| **Face recognition**      | 1:N, tốc độ &lt; 0.5 giây, độ chính xác &gt; 99.7%, chống ảnh 2D |
| **Dung lượng lưu trữ**    | 10,000 khuôn mặt \| 10,000 vân tay \| 100,000 bản ghi điểm danh  |
| **Giao tiếp mạng**        | TCP/IP, WiFi (tùy model), Push SDK (ADMS protocol)               |
| **Giao tiếp phần cứng**   | RS-232, RS-485, Wiegand 26/34, USB Host/Client                   |
| **Màn hình**              | 4.3 inch TFT màu, cảm ứng                                        |
| **Nguồn điện**            | 12V DC, 3A                                                       |
| **Môi trường**            | \-20°C đến 60°C, IP65 (chống bụi và nước)                        |
| **Ngôn ngữ firmware**     | Tiếng Việt hỗ trợ                                                |

## **1.2. Protocol Communication - ADMS (Push SDK)**

ZKTeco SenseFace 4A sử dụng giao thức ADMS (Attendance Data Management System) - còn gọi là Push SDK. Đặc điểm quan trọng:

- DEVICE là client - thiết bị chủ động gửi dữ liệu lên server, không phải server poll xuống thiết bị
- SERVER là receiver - phải implement endpoint để nhận event từ thiết bị
- Giao thức HTTP/HTTPS, text-based, không phải JSON (dạng form-encoded hoặc plain text)
- Thiết bị giữ offline queue - khi mất kết nối vẫn lưu log, tự sync khi có mạng lại
- Server gửi command xuống thiết bị qua heartbeat response (không phải push trực tiếp)

Khác biệt quan trọng so với webhook thông thường: server KHÔNG thể push command trực tiếp xuống thiết bị. Thay vào đó, thiết bị poll server định kỳ (heartbeat), và server trả lời với command trong response body.

# **2\. LUỒNG GIAO TIẾP TỔNG QUAN**

## **2.1. Initialization Flow - Kết nối lần đầu**

\[ZKTeco Device boot / network reconnect\]

Serial: ABC12345 | IP: 192.168.1.100

↓ GET /iclock/cdata?SN=ABC12345&options=all&pushver=2.2

\[Fuwa AMS Server - /iclock/cdata GET\]

1\. Tra serial number trong bảng devices

2\. Cập nhật last_online_at

3\. Trả config cho device

↓ Response: cấu hình sync interval, timezone

\[Device\] nhận config, bắt đầu push attendance data

POST /iclock/cdata?SN=ABC12345&table=ATTLOG&Stamp=0

## **2.2. Normal Operation - Vòng lặp hàng ngày**

Loop mỗi 30 giây (heartbeat interval):

\[Device\] GET /iclock/getrequest?SN=ABC12345

→ Server: trả command nếu có, hoặc 'OK'

\[Event xảy ra: NV quét mặt/vân tay\]

\[Device\] xử lý nhận dạng cục bộ (không cần server)

\[Device\] lưu vào offline queue

\[Sau khi xử lý / hoặc theo interval\]

\[Device\] POST /iclock/cdata?SN=ABC12345&table=ATTLOG&Stamp=LAST

Body: USER_ID TIMESTAMP STATUS VERIFY

→ Server: OK: 1 (xác nhận N records)

# **3\. SERVER ENDPOINTS CẦN IMPLEMENT**

Server phải implement ĐÚNG các endpoint này theo ADMS protocol. ZKTeco firmware cứng-code URL path, không thể thay đổi phía device.

## **3.1. Bảng tổng hợp endpoints**

| **Endpoint**       | **Method** | **Mô tả**                                          |
| ------------------ | ---------- | -------------------------------------------------- |
| /iclock/cdata      | **GET**    | Device đăng ký / handshake lần đầu. Trả về config. |
| /iclock/cdata      | **POST**   | Device push attendance log lên server.             |
| /iclock/getrequest | **GET**    | Heartbeat: device hỏi server có command không.     |
| /iclock/devicecmd  | **POST**   | Device báo kết quả thực thi command từ server.     |

## **3.2. GET /iclock/cdata - Device Registration**

### **Request từ Device**

GET /iclock/cdata?SN=ABC12345&options=all&pushver=2.2&language=8 HTTP/1.1

Host: 192.168.1.10:80

User-Agent: ZKADMS/2.2

Query params:

SN = Serial number của thiết bị

options = all (yêu cầu tất cả option)

pushver = phiên bản Push SDK (2.2)

language = 8 (tiếng Anh mặc định)

### **Response từ Server**

HTTP/1.1 200 OK

Content-Type: text/plain

GET OPTION FROM: ABC12345

ATTLOGStamp=0

OPERLOGStamp=9999

ATTPHOTOStamp=0

ErrorDelay=30

Delay=10

TransTimes=00:00;14:05

TransInterval=1

TransFlag=TransData AttLog

TimeZone=7

Realtime=1

Encrypt=None

| **Field**       | **Ý nghĩa**                                                                                            |
| --------------- | ------------------------------------------------------------------------------------------------------ |
| ATTLOGStamp=0   | Timestamp mốc sync. 0 = sync từ đầu. Sau mỗi lần sync thành công, cập nhật theo timestamp record cuối. |
| ErrorDelay=30   | Giây chờ trước khi retry khi có lỗi                                                                    |
| Delay=10        | Giây giữa các lần heartbeat getrequest                                                                 |
| TransInterval=1 | Phút giữa các lần push attendance data tự động                                                         |
| Realtime=1      | 1 = push ngay khi có sự kiện (không chờ interval)                                                      |
| TimeZone=7      | UTC+7 (Việt Nam)                                                                                       |

### **FastAPI Implementation**

\# backend/app/api/webhook.py

@router.get('/iclock/cdata')

async def device_handshake(SN: str, db: AsyncSession = Depends(get_db)):

device = await db.scalar(

select(Device).where(Device.serial_number == SN, Device.is_active == True)

)

if not device:

raise HTTPException(status_code=401, detail='Unknown device')

\# Cập nhật last_online_at

device.last_online_at = datetime.utcnow()

await db.commit()

\# Lấy timestamp record chấm công mới nhất của device này

last_stamp = await get_last_attlog_stamp(db, device.id)

response_text = (

f'GET OPTION FROM: {SN}\\n'

f'ATTLOGStamp={last_stamp}\\n'

f'OPERLOGStamp=9999\\n'

f'ErrorDelay=30\\n'

f'Delay=10\\n'

f'TransInterval=1\\n'

f'TransFlag=TransData AttLog\\n'

f'TimeZone=7\\n'

f'Realtime=1\\n'

f'Encrypt=None\\n'

)

return PlainTextResponse(response_text)

## **3.3. POST /iclock/cdata - Attendance Data Push**

### **Request từ Device**

POST /iclock/cdata?SN=ABC12345&table=ATTLOG&Stamp=1718620800 HTTP/1.1

Host: 192.168.1.10:80

Content-Type: text/plain

ATTLOG

12345 2026-07-17 08:22:05 0 1 0 0

12346 2026-07-17 08:23:11 0 15 0 0

00099 2026-07-17 08:35:44 0 2 0 0

Format mỗi dòng ATTLOG: USER_ID TAB DATETIME TAB STATUS TAB VERIFY TAB RESERVED TAB WORKCODE

### **Ý nghĩa các trường trong ATTLOG**

| **Trường**   | **Ví dụ**           | **Ý nghĩa chi tiết**                                         |
| ------------ | ------------------- | ------------------------------------------------------------ |
| **USER_ID**  | 12345               | device_user_id - map với employees.device_user_id trong DB   |
| **DATETIME** | 2026-07-17 08:22:05 | Thời gian sự kiện theo đồng hồ thiết bị (cần sync time)      |
| **STATUS**   | 0                   | 0=Check-in \| 1=Check-out \| 4=OT-in \| 5=OT-out             |
| **VERIFY**   | 1 hoặc 15           | 0=Password \| 1=Fingerprint \| 3=Card \| 15=Face Recognition |
| **RESERVED** | 0                   | Luôn là 0 với SenseFace 4A                                   |
| **WORKCODE** | 0                   | Work code (chức năng phụ), thường = 0                        |

### **Response từ Server**

HTTP/1.1 200 OK

Content-Type: text/plain

OK: 3

\# OK: N - N là số record đã nhận thành công

\# Device sẽ xóa các record này khỏi offline queue

### **FastAPI Implementation**

\# backend/app/api/webhook.py

@router.post('/iclock/cdata')

async def receive_attlog(

SN: str,

table: str = 'ATTLOG',

Stamp: int = 0,

request: Request = None,

db: AsyncSession = Depends(get_db)

):

\# Validate device

device = await get_device_by_serial(db, SN)

if not device:

return PlainTextResponse('ERROR')

body = await request.body()

body_text = body.decode('utf-8')

\# Parse ATTLOG lines

lines = body_text.strip().split('\\n')

count = 0

for line in lines:

if line.startswith('ATTLOG') or not line.strip():

continue

parts = line.strip().split('\\t')

if len(parts) < 4:

continue

user_id, dt_str, status, verify = parts\[0\], parts\[1\], parts\[2\], parts\[3\]

\# Lưu raw event vào device_events

event = DeviceEvent(

device_id=device.id,

device_user_id=user_id,

event_type='checkin' if status == '0' else 'checkout',

event_time=datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S'),

raw_payload={

'user_id': user_id, 'datetime': dt_str,

'status': status, 'verify': verify

},

processed=False

)

db.add(event)

await db.flush()

\# Enqueue background job

q.enqueue(process_device_event, str(event.id))

count += 1

await db.commit()

device.last_online_at = datetime.utcnow()

await db.commit()

return PlainTextResponse(f'OK: {count}')

## **3.4. GET /iclock/getrequest - Heartbeat & Command Dispatch**

### **Request từ Device**

GET /iclock/getrequest?SN=ABC12345 HTTP/1.1

Host: 192.168.1.10:80

\# Device gửi request này mỗi 'Delay' giây (cấu hình ở bước handshake)

\# Mục đích: (1) báo hiệu device còn sống, (2) nhận command từ server

### **Response khi KHÔNG có command**

HTTP/1.1 200 OK

Content-Type: text/plain

OK

\# Thiết bị nhận OK = không làm gì, tiếp tục hoạt động bình thường

### **Response khi CÓ command**

HTTP/1.1 200 OK

Content-Type: text/plain

C:1:DATA QUERY ATTLOG StartTime=2026-07-01 00:00:00 EndTime=2026-07-17 23:59:59

\# Format: C:&lt;CommandID&gt;:&lt;CommandText&gt;

\# CommandID: số nguyên tăng dần, dùng để track kết quả

## **3.5. POST /iclock/devicecmd - Command Result**

POST /iclock/devicecmd?SN=ABC12345 HTTP/1.1

Content-Type: text/plain

ID=1&Return=0&CMD=DATA QUERY ATTLOG StartTime=...

\# Return=0: thành công | Return khác 0: thất bại

\# Server lưu kết quả vào device_commands table để tracking

### **FastAPI Implementation (cả 2 endpoints)**

@router.get('/iclock/getrequest')

async def heartbeat(SN: str, db: AsyncSession = Depends(get_db)):

device = await get_device_by_serial(db, SN)

if not device:

return PlainTextResponse('OK')

device.last_online_at = datetime.utcnow()

\# Kiểm tra có command pending không

pending_cmd = await db.scalar(

select(DeviceCommand)

.where(DeviceCommand.device_id == device.id,

DeviceCommand.status == 'pending')

.order_by(DeviceCommand.created_at)

.limit(1)

)

await db.commit()

if not pending_cmd:

return PlainTextResponse('OK')

\# Mark as sent

pending_cmd.status = 'sent'

await db.commit()

return PlainTextResponse(f'C:{pending_cmd.id}:{pending_cmd.command_text}')

@router.post('/iclock/devicecmd')

async def command_result(SN: str, request: Request, db: AsyncSession = Depends(get_db)):

body = (await request.body()).decode('utf-8')

params = dict(p.split('=', 1) for p in body.split('&') if '=' in p)

cmd_id = int(params.get('ID', 0))

return_code = int(params.get('Return', -1))

cmd = await db.get(DeviceCommand, cmd_id)

if cmd:

cmd.status = 'done' if return_code == 0 else 'error'

cmd.result_code = return_code

await db.commit()

return PlainTextResponse('OK')

# **4\. SERVER → DEVICE: DANH SÁCH COMMAND**

Server KHÔNG push command trực tiếp. Command được xếp vào queue DeviceCommand, trả cho device qua heartbeat getrequest tiếp theo. Độ trễ tối đa = heartbeat interval (10-30 giây).

| **Command**                         | **Cú pháp**                                                                     | **Tác dụng**                                                             |
| ----------------------------------- | ------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| **NHÂN VIÊN**                       |                                                                                 |                                                                          |
| **Thêm nhân viên**                  | DATA SETUP User Pin=12345 Name=Nguyen Van A Password= Card=0 Group=0 TimeZone=0 | Sync 1 nhân viên từ server xuống device                                  |
| **Xóa nhân viên**                   | DATA DELETE User Pin=12345                                                      | Xóa nhân viên khỏi device khi nghỉ việc                                  |
| **THỜI GIAN**                       |                                                                                 |                                                                          |
| **Sync đồng hồ**                    | DATE TIME:2026-07-17 08:30:00                                                   | Đồng bộ đồng hồ thiết bị theo server. Quan trọng để timestamp chính xác. |
| **DỮ LIỆU CHẤM CÔNG**               |                                                                                 |                                                                          |
| **Query log theo khoảng thời gian** | DATA QUERY ATTLOG StartTime=2026-07-01 00:00:00 EndTime=2026-07-17 23:59:59     | Yêu cầu device gửi lại log trong khoảng thời gian                        |
| **Xóa toàn bộ log**                 | DATA DELETE ATTLOG                                                              | Cẩn thận - xóa toàn bộ log trên device. Dùng sau khi đã sync hết.        |
| **THIẾT BỊ**                        |                                                                                 |                                                                          |
| **Reboot**                          | REBOOT                                                                          | Khởi động lại thiết bị từ xa                                             |
| **Lấy thông tin thiết bị**          | INFO                                                                            | Lấy firmware version, capacity, network info                             |

## **4.1. Implementation - Enqueue Command**

\# backend/app/services/device_service.py

async def enqueue_command(db: AsyncSession, device_id: str, command: str) -> DeviceCommand:

'''Thêm command vào queue. Device sẽ nhận command này ở heartbeat tiếp theo.'''

cmd = DeviceCommand(

device_id=device_id,

command_text=command,

status='pending', # pending -> sent -> done/error

)

db.add(cmd)

await db.commit()

return cmd

\# Sync đồng hồ thiết bị

async def sync_device_time(db: AsyncSession, device_id: str):

now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

await enqueue_command(db, device_id, f'DATE TIME:{now}')

\# Push 1 nhân viên xuống thiết bị

async def sync_user_to_device(db: AsyncSession, device_id: str, employee: Employee):

cmd = (

f'DATA SETUP User\\n'

f'Pin={employee.device_user_id}\\tName={employee.full_name}\\t'

f'Password=\\tCard=0\\tGroup=1\\tTimeZone=0\\t'

f'Privelege=0\\tVerify=0'

)

await enqueue_command(db, device_id, cmd)

\# Xóa nhân viên khỏi thiết bị (khi nghỉ việc)

async def delete_user_from_device(db: AsyncSession, device_id: str, device_user_id: str):

await enqueue_command(db, device_id, f'DATA DELETE User\\nPin={device_user_id}')

# **5\. BACKGROUND JOB: PROCESS DEVICE EVENT**

Đây là logic quan trọng nhất - nhận raw event từ device và tạo attendance_record có status đúng.

\# backend/app/jobs/process_device_event.py

def process_device_event(event_id: str):

'''RQ job - chạy bất đồng bộ sau khi webhook nhận event.'''

with get_sync_db() as db: # Sync session cho RQ worker

event = db.get(DeviceEvent, event_id)

if not event or event.processed:

return

\# 1. Map device_user_id -> employee

employee = db.scalar(

select(Employee)

.where(Employee.device_user_id == event.device_user_id,

Employee.is_active == True)

)

if not employee:

event.processed = True

event.error = f'Unknown device_user_id: {event.device_user_id}'

db.commit()

return

\# 2. Lấy ca làm của nhân viên

shift = db.get(Shift, employee.shift_id)

event_date = event.event_time.date()

\# 3. Upsert attendance_record

record = db.scalar(

select(AttendanceRecord)

.where(AttendanceRecord.employee_id == employee.id,

AttendanceRecord.date == event_date,

AttendanceRecord.shift_id == shift.id)

)

event_type = event.event_type # 'checkin' or 'checkout'

if not record:

record = AttendanceRecord(

employee_id=employee.id,

shift_id=shift.id,

date=event_date,

type='onsite',

source_event_id=event.id,

)

db.add(record)

if event_type == 'checkin' and not record.check_in_time:

record.check_in_time = event.event_time

if event_type == 'checkout':

record.check_out_time = event.event_time

\# 4. Tính trạng thái

record.status = calculate_status(record, shift)

event.processed = True

event.processed_at = datetime.utcnow()

db.commit()

\# 5. Invalidate Redis cache

redis_client.delete(f'dashboard:summary:{event_date}')

def calculate_status(record: AttendanceRecord, shift: Shift) -> str:

if not record.check_in_time:

return 'absent'

if not record.check_out_time:

return 'incomplete' # Cuối ngày cron job sẽ chạy lại

\# Deadline check-in = shift.start_time + tolerance_minutes

shift_start = datetime.combine(record.date, shift.start_time)

deadline = shift_start + timedelta(minutes=shift.tolerance_minutes)

if record.check_in_time <= deadline:

return 'on_time'

else:

return 'late'

# **6\. THIẾT LẬP THIẾT BỊ LẦN ĐẦU**

## **6.1. Cấu hình thiết bị trỏ về Fuwa AMS Server**

- Truy cập màn hình Admin trên thiết bị: Main Menu > Communication > ADMS
- Enable: bật tùy chọn ADMS/Push SDK
- Server Address: nhập IP hoặc domain của server Fuwa AMS
- Server Port: 80 (HTTP) hoặc 443 (HTTPS)
- Heartbeat Interval: 10 giây (khuyến nghị)
- Real-time upload: ON - push ngay khi có sự kiện

LƯU Ý: Thiết bị và server phải cùng mạng LAN hoặc thiết bị phải có thể reach domain/IP của server. Với on-premise deployment, thiết bị và server thường cùng LAN nội bộ.

## **6.2. Bảng device_commands - Tracking command lifecycle**

| **Trường**   | **Kiểu**    | **Values**              | **Mô tả**                            |
| ------------ | ----------- | ----------------------- | ------------------------------------ |
| id           | INTEGER     | Auto-increment          | CommandID trả cho device             |
| device_id    | UUID        | FK devices              |                                      |
| command_text | TEXT        | Chuỗi command           | Ví dụ: DATE TIME:2026-07-17 08:00:00 |
| status       | VARCHAR     | pending/sent/done/error | Lifecycle của command                |
| result_code  | INTEGER     | 0=OK, else=error        | Return code từ device                |
| created_at   | TIMESTAMPTZ |                         |                                      |

# **7\. TEST CASES**

Phải test đủ tất cả các case dưới đây trước khi go-live với khách hàng. Dùng thiết bị ZKTeco thật để test - không có emulator.

## **7.1. Test tích hợp cơ bản**

| **#**     | **Test case**                        | **Cách thực hiện**                          | **Expected result**                                      |
| --------- | ------------------------------------ | ------------------------------------------- | -------------------------------------------------------- |
| **TC-01** | Device handshake thành công          | Cấu hình ADMS trên device, bật nguồn        | last_online_at cập nhật trong DB, device status = Online |
| **TC-02** | Device không đúng serial được reject | Config ADMS với serial giả                  | Server log 401, không tạo record                         |
| **TC-03** | Chấm công face - đúng giờ            | Quét mặt trước deadline ca                  | attendance_records.status = on_time, verify=15           |
| **TC-04** | Chấm công fingerprint - muộn         | Quét vân tay sau deadline                   | attendance_records.status = late, verify=1               |
| **TC-05** | Check-out ghi nhận đúng              | Quét mặt lần 2 cuối ca (STATUS=1)           | check_out_time cập nhật, status không đổi                |
| **TC-06** | Device user chưa enroll trong DB     | Quét mặt user không có trong bảng employees | device_events lưu với error, không tạo attendance_record |
| **TC-07** | Kiosk hiển thị realtime              | Sau khi quét mặt, chờ 5-10 giây             | Kiosk screen hiển thị tên NV + trạng thái mới            |

## **7.2. Test offline resilience**

| **#**     | **Test case**                              | **Cách thực hiện**                             | **Expected result**                                                |
| --------- | ------------------------------------------ | ---------------------------------------------- | ------------------------------------------------------------------ |
| **TC-08** | Device offline - có người chấm công        | Rút cáp mạng, nhiều NV quét mặt, cắm lại mạng  | Device tự sync toàn bộ offline records. Tất cả xuất hiện trong DB. |
| **TC-09** | Server restart - device reconnect          | Restart Docker container backend               | Device tự reconnect sau heartbeat timeout, không mất dữ liệu       |
| **TC-10** | Duplicate event không tạo duplicate record | Gửi cùng 1 event 2 lần (simulate device retry) | Chỉ có 1 attendance_record, không duplicate                        |

## **7.3. Test command xuống thiết bị**

| **#**     | **Test case**                    | **Cách thực hiện**                      | **Expected result**                                           |
| --------- | -------------------------------- | --------------------------------------- | ------------------------------------------------------------- |
| **TC-11** | Sync time thành công             | API POST /api/devices/{id}/sync-time    | device_commands.status = done, đồng hồ device đúng giờ server |
| **TC-12** | Add user xuống device            | Thêm NV mới trên web, click Sync device | NV mới có thể quét mặt/vân tay tại thiết bị                   |
| **TC-13** | Delete user khỏi device          | Soft-delete NV trên web                 | NV bị xóa không quét được nữa tại thiết bị                    |
| **TC-14** | Command timeout - device offline | Gửi command khi device đang offline     | Command nằm ở pending, execute khi device online lại          |

# **8\. TROUBLESHOOTING & LỖI THƯỜNG GẶP**

| **Triệu chứng**                                     | **Nguyên nhân phổ biến**                                | **Cách xử lý**                                                                                |
| --------------------------------------------------- | ------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| **Device không gửi data lên server**                | Server IP/port sai trong config ADMS                    | Kiểm tra lại IP, port trong menu ADMS trên device. Ping từ device đến server.                 |
| **Timestamp sai lệch so với thực tế**               | Đồng hồ device không đồng bộ với server                 | Gửi command DATE TIME từ server. Setup auto sync-time trong cron job hàng ngày.               |
| **Nhân viên quét mặt OK nhưng không ra trên web**   | device_user_id không match với employees.device_user_id | Kiểm tra bảng device_events - xem trường device_user_id. So với employees.device_user_id.     |
| **RQ Worker không xử lý job**                       | Worker container bị crash hoặc Redis mất kết nối        | docker compose ps, restart worker. Kiểm tra Redis connection.                                 |
| **Device báo lỗi kết nối mạng**                     | Firewall block, hoặc server không có HTTPS cert hợp lệ  | Thử với HTTP trước để isolate. Kiểm tra nginx SSL cert. Device thường không verify cert.      |
| **Cùng 1 người chấm 2 lần cùng ngày tạo duplicate** | UNIQUE constraint chưa được xử lý đúng trong job        | Kiểm tra logic upsert trong process_device_event. UNIQUE key: (employee_id, shift_id, date).  |
| **Command gửi xuống device không được execute**     | Device chưa heartbeat đủ lâu, hoặc command syntax sai   | Kiểm tra device_commands.status. Log heartbeat request để confirm device đang gọi getrequest. |

# **9\. CHECKLIST TRIỂN KHAI TẠI KHÁCH HÀNG**

Thực hiện theo thứ tự. Không bỏ qua bất kỳ bước nào, đặc biệt là TC-03 đến TC-07 trước khi handover.

| **✓** | **Hành động**                                                     | **Xác nhận** |
| ----- | ----------------------------------------------------------------- | ------------ |
| □     | 1\. Server deploy thành công, /health trả về OK                   |              |
| □     | 2\. Tạo device record trong DB với serial number đúng             |              |
| □     | 3\. Cấu hình ADMS trên thiết bị (IP server, port, interval)       |              |
| □     | 4\. Xác nhận GET /iclock/cdata handshake thành công (xem log)     |              |
| □     | 5\. Sync thời gian thiết bị từ server                             |              |
| □     | 6\. Tạo toàn bộ nhân viên trong web, điền device_user_id          |              |
| □     | 7\. Sync danh sách nhân viên xuống thiết bị                       |              |
| □     | 8\. Test TC-03: 1 nhân viên quét mặt đúng giờ - xác nhận trên web |              |
| □     | 9\. Test TC-04: quét mặt muộn - xác nhận status = Muộn            |              |
| □     | 10\. Test TC-07: kiosk hiển thị kết quả trong 10 giây             |              |
| □     | 11\. Test TC-08: offline resilience - rút cáp và cắm lại          |              |
| □     | 12\. Hướng dẫn HR cách thêm nhân viên mới + assign device_user_id |              |
| □     | 13\. Hướng dẫn IT cách xử lý khi device offline                   |              |
| □     | 14\. Để hệ thống chạy thử 1 ngày làm việc đầy đủ trước handover   |              |
| □     | 15\. Handover: hướng dẫn quy trình support khi có vấn đề          |              |

# **10\. QUICK REFERENCE - TÓM TẮT KỸ THUẬT**

| **SERVER ENDPOINTS (device gọi vào)**  | **ATTLOG CODES**             |
| -------------------------------------- | ---------------------------- |
| **GET /iclock/cdata - Handshake**      | **STATUS 0 = Check-in**      |
| POST /iclock/cdata - Attendance push   | STATUS 1 = Check-out         |
| **GET /iclock/getrequest - Heartbeat** | VERIFY 1 = Fingerprint       |
| POST /iclock/devicecmd - Cmd result    | VERIFY 15 = Face Recognition |
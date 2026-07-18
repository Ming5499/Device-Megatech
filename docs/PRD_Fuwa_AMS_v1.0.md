**PRODUCT REQUIREMENTS DOCUMENT**

**HỆ THỐNG QUẢN LÝ CHẤM CÔNG**

Fuwa Chấm Công - Phase 1

| **Sản phẩm:**   | Fuwa Attendance Management System      |
| --------------- | -------------------------------------- |
| **Phiên bản:**  | v1.0 - Draft                           |
| **Ngày tạo:**   | 07/2026                                |
| **Tác giả:**    | Nguyễn Phan Anh Minh                   |
| **Khách hàng:** | Megatech Technology Solutions Co., Ltd |
| **Trạng thái:** | Chờ review & ký duyệt                  |

Đà Nẵng, tháng 7 năm 2026

# **1\. TỔNG QUAN SẢN PHẨM**

## **1.1. Mô tả sản phẩm**

Fuwa Attendance Management System (Fuwa AMS) là phần mềm quản lý chấm công doanh nghiệp, được phát triển để tích hợp với thiết bị phần cứng chấm công (ZKTeco, camera AI, đầu đọc vân tay) của Megatech Technology Solutions. Phần mềm thay thế hoàn toàn quy trình ghi chép thủ công bằng sổ giấy, cung cấp dữ liệu chấm công real-time cho ban lãnh đạo và bộ phận nhân sự.

Phần mềm được thiết kế theo mô hình on-premise - mỗi doanh nghiệp khách hàng triển khai trên server riêng, dữ liệu độc lập hoàn toàn. Megatech bundle phần mềm kèm phần cứng khi bán cho khách hàng cuối.

## **1.2. Vấn đề cần giải quyết**

| **#** | **Vấn đề**                                                   | **Giải pháp Fuwa AMS**                                     |
| ----- | ------------------------------------------------------------ | ---------------------------------------------------------- |
| 1     | Ghi chép chấm công thủ công bằng sổ tay, dễ sai, khó tra cứu | Thiết bị tự động ghi nhận, dữ liệu lưu ngay vào hệ thống   |
| 2     | Không biết nhân viên đi muộn hay vắng theo thời gian thực    | Dashboard real-time, alert tự động khi phát hiện muộn/vắng |
| 3     | Tổng hợp báo cáo cuối tháng mất nhiều ngày nhập liệu Excel   | Báo cáo tự động theo kỳ, xuất Excel 1 click                |
| 4     | Khó quản lý nhiều ca làm việc khác nhau (sáng, chiều, tối)   | Cấu hình linh hoạt nhiều ca, phân công nhân viên theo ca   |
| 5     | Nhân viên remote không có cơ chế xác nhận địa điểm           | Chấm công GPS kết hợp với xác thực tọa độ                  |

## **1.3. Phạm vi Phase 1**

Phase 1 tập trung vào core chấm công và quản lý nhân sự cơ bản. Các tính năng nâng cao (mobile app, AI camera, multi-tenant SaaS) sẽ thuộc Phase 2 trở đi.

- Web application (React) chạy trên browser - desktop/tablet
- Backend API (FastAPI + PostgreSQL)
- Tích hợp thiết bị ZKTeco SenseFace 4A (face + fingerprint)
- Quản lý: nhân viên, ca làm, phòng ban, cơ sở
- Chấm công: onsite (qua thiết bị) + remote (GPS)
- Báo cáo tổng hợp tháng, xuất Excel
- Deploy on-premise bằng Docker Compose

# **2\. ĐỐI TƯỢNG NGƯỜI DÙNG (ACTORS)**

| **Vai trò**                     | **Tên hệ thống** | **Mô tả**                                      | **Quyền chính**                                                 |
| ------------------------------- | ---------------- | ---------------------------------------------- | --------------------------------------------------------------- |
| **Giám đốc / Chủ doanh nghiệp** | **DIRECTOR**     | Người dùng cao nhất, có toàn quyền hệ thống    | Xem tất cả báo cáo, cài đặt hệ thống, quản lý toàn bộ nhân viên |
| **Trưởng phòng Nhân sự**        | **HR**           | Quản lý nhân sự, duyệt giải trình, xem báo cáo | Thêm/sửa nhân viên, xem toàn bộ chấm công, xuất báo cáo         |
| **Nhân viên**                   | **EMPLOYEE**     | Người lao động thông thường                    | Xem lịch cá nhân, nộp giải trình vắng/muộn, chấm công remote    |
| **Bảo vệ / Nhân viên cổng**     | **GUARD**        | Vận hành màn hình kiosk tại cổng               | Xem kết quả check-in real-time, đăng ký khách thủ công          |

# **3\. KIẾN TRÚC TỔNG QUAN**

## **3.1. Stack công nghệ**

| **Tầng**          | **Công nghệ**            | **Ghi chú**                        |
| ----------------- | ------------------------ | ---------------------------------- |
| **Frontend**      | React 18 + Tailwind CSS  | SPA, responsive tablet/desktop     |
| **Backend API**   | FastAPI (Python 3.11+)   | REST API, JWT auth                 |
| **Database**      | PostgreSQL 16            | Primary datastore                  |
| **Cache / Queue** | Redis + RQ (Redis Queue) | Background jobs, device polling    |
| **Hardware**      | ZKTeco SenseFace 4A      | Push SDK / ADMS protocol           |
| **Deploy**        | Docker Compose           | On-premise, mỗi khách 1 server     |
| **Kiosk**         | Web browser chế độ kiosk | Token auth, không cần Odoo session |

## **3.2. Mô hình triển khai**

Mỗi doanh nghiệp khách hàng = 1 bộ server độc lập. Megatech cài đặt và bàn giao, developer remote hỗ trợ khi có bug.

| **Thành phần**       | **Chi tiết**                           |
| -------------------- | -------------------------------------- |
| **Server tối thiểu** | 4 CPU / 8GB RAM / 100GB SSD            |
| **OS**               | Ubuntu 22.04 LTS                       |
| **Network**          | LAN nội bộ + port mở cho ZKTeco device |
| **Backup**           | PostgreSQL dump tự động hàng ngày      |
| **Update**           | git pull + docker compose up -d        |

# **4\. TÍNH NĂNG CHI TIẾT**

Mức ưu tiên: P0 = Bắt buộc (không có không go-live) · P1 = Quan trọng (release ngay sau P0) · P2 = Nice-to-have (Phase 2)

## **4.1. Xác thực & Phân quyền**

| **ID**      | **Tính năng**       | **Mô tả**                                                                     | **Ưu tiên** | **Ghi chú** |
| ----------- | ------------------- | ----------------------------------------------------------------------------- | ----------- | ----------- |
| **AUTH-01** | **Đăng nhập**       | Email + mật khẩu, JWT token, refresh token 7 ngày                             | **P0**      |             |
| **AUTH-02** | **Phân quyền role** | 4 role: DIRECTOR / HR / EMPLOYEE / GUARD, kiểm tra từng API                   | **P0**      |             |
| **AUTH-03** | **Đăng xuất**       | Xóa token client-side, blacklist server-side                                  | **P0**      |             |
| **AUTH-04** | **Đổi mật khẩu**    | Nhân viên tự đổi mật khẩu cá nhân                                             | **P1**      |             |
| **AUTH-05** | **Reset mật khẩu**  | HR/Director reset password cho nhân viên, gửi email tạm                       | **P1**      |             |
| **AUTH-06** | **Kiosk token**     | Token đặc biệt cho màn hình bảo vệ, không expire, không phải JWT thông thường | **P0**      |             |

## **4.2. Dashboard (Tổng quan)**

Màn hình mặc định sau đăng nhập. Hiển thị trạng thái chấm công ngày hôm nay của toàn công ty.

| **ID**      | **Tính năng**         | **Mô tả**                                                            | **Ưu tiên** | **Ghi chú** |
| ----------- | --------------------- | -------------------------------------------------------------------- | ----------- | ----------- |
| **DASH-01** | **KPI Cards**         | 4 thẻ: Tổng nhân viên / Đúng giờ hôm nay / Đi muộn / Làm remote      | **P0**      |             |
| **DASH-02** | **Danh sách hôm nay** | List 6-10 nhân viên mới chấm công gần nhất, kèm trạng thái           | **P0**      |             |
| **DASH-03** | **Nhân sự theo PB**   | Bar chart số nhân viên mỗi phòng ban                                 | **P0**      |             |
| **DASH-04** | **Ca đang áp dụng**   | Grid 4 ca, hiển thị tên ca / giờ / số NV đang áp dụng                | **P0**      |             |
| **DASH-05** | **Xem tất cả**        | Link 'Xem tất cả →' dẫn sang trang Chấm công                         | **P0**      |             |
| **DASH-06** | **Alert vắng**        | Badge/banner cảnh báo số nhân viên chưa chấm công sau 30 phút vào ca | **P1**      |             |

## **4.3. Lịch chấm công**

Xem lịch sử chấm công toàn công ty dạng calendar grid theo tháng.

| **ID**     | **Tính năng**           | **Mô tả**                                                                            | **Ưu tiên** | **Ghi chú** |
| ---------- | ----------------------- | ------------------------------------------------------------------------------------ | ----------- | ----------- |
| **CAL-01** | **Grid tháng**          | Rows = nhân viên, Columns = ngày, mỗi ô = trạng thái ĐG/M/V/!/T                      | **P0**      |             |
| **CAL-02** | **Legend**              | 5 loại: Đúng giờ (xanh) / Muộn (vàng) / Vắng (đỏ) / Chưa hoàn tất (!) / Chấm tay (T) | **P0**      |             |
| **CAL-03** | **Điều hướng tháng**    | Nút &lt; &gt; để chuyển tháng trước/sau                                              | **P0**      |             |
| **CAL-04** | **Bộ lọc**              | 3 filter: Phòng ban / Ca làm / Nhân viên cụ thể                                      | **P0**      |             |
| **CAL-05** | **Click vào ô**         | Popup chi tiết: giờ vào/ra, thiết bị, loại (onsite/remote)                           | **P1**      |             |
| **CAL-06** | **Highlight cuối tuần** | Cột T7/CN background khác màu                                                        | **P1**      |             |

## **4.4. Chấm công (Daily Log)**

Xem log chấm công của tất cả nhân viên trong 1 ngày cụ thể.

| **ID**     | **Tính năng**       | **Mô tả**                                                              | **Ưu tiên** | **Ghi chú** |
| ---------- | ------------------- | ---------------------------------------------------------------------- | ----------- | ----------- |
| **LOG-01** | **Bảng log ngày**   | Cột: Nhân viên / Phòng ban / Ca / Giờ vào / Giờ ra / Trạng thái / Loại | **P0**      |             |
| **LOG-02** | **Bộ lọc**          | 4 filter: Ngày / Phòng ban / Ca làm / Trạng thái                       | **P0**      |             |
| **LOG-03** | **Loại chấm công**  | Onsite (thiết bị) vs Remote (GPS) - hiển thị rõ ràng                   | **P0**      |             |
| **LOG-04** | **Thêm thủ công**   | HR/Director thêm bản ghi chấm công thủ công kèm lý do                  | **P1**      |             |
| **LOG-05** | **Sửa bản ghi**     | Chỉnh giờ vào/ra sai, ghi log ai sửa lúc mấy giờ                       | **P1**      |             |
| **LOG-06** | **Xuất Excel ngày** | Export log 1 ngày ra file .xlsx                                        | **P1**      |             |

## **4.5. Quản lý Nhân viên**

| **ID**     | **Tính năng**         | **Mô tả**                                                                   | **Ưu tiên** | **Ghi chú**               |
| ---------- | --------------------- | --------------------------------------------------------------------------- | ----------- | ------------------------- |
| **EMP-01** | **Danh sách**         | Table với filter: tên/chức danh / phòng ban / ca / vai trò                  | **P0**      |                           |
| **EMP-02** | **Thêm nhân viên**    | Form: họ tên, email, mật khẩu tạm, chức danh, phòng ban, ca, cơ sở, vai trò | **P0**      |                           |
| **EMP-03** | **Mã thiết bị**       | Field: Device User ID (map với ZKTeco enrollment), fingerprint_id           | **P0**      | Core hardware integration |
| **EMP-04** | **Sửa thông tin**     | Cập nhật tất cả thông tin nhân viên                                         | **P0**      |                           |
| **EMP-05** | **Xóa / Vô hiệu hóa** | Soft delete - giữ lịch sử chấm công                                         | **P0**      |                           |
| **EMP-06** | **Remote flag**       | Toggle cho phép chấm công remote hay không                                  | **P0**      |                           |
| **EMP-07** | **Ảnh đại diện**      | Upload ảnh, dùng cho kiosk screen                                           | **P1**      |                           |
| **EMP-08** | **Profile page**      | Click vào tên xem mini calendar cá nhân + thống kê tháng                    | **P1**      |                           |
| **EMP-09** | **Import Excel**      | Upload file .xlsx để thêm nhiều nhân viên cùng lúc                          | **P2**      |                           |

## **4.6. Ca làm, Phòng ban & Cơ sở**

| **ID**       | **Tính năng**           | **Mô tả**                                                             | **Ưu tiên** | **Ghi chú** |
| ------------ | ----------------------- | --------------------------------------------------------------------- | ----------- | ----------- |
| **SHIFT-01** | **Tạo ca làm**          | Form: tên ca / giờ vào / giờ ra / cho phép trễ (phút) / ngày làm việc | **P0**      |             |
| **SHIFT-02** | **Ca mặc định**         | Checkbox 'Ca mặc định' - gán tự động cho nhân viên mới                | **P0**      |             |
| **SHIFT-03** | **Sửa/Ngừng ca**        | Sửa thông tin ca, ngừng hoạt động (không xóa để giữ lịch sử)          | **P0**      |             |
| **SHIFT-04** | **Danh sách phòng ban** | Tạo/sửa/xóa phòng ban, hiển thị số nhân viên                          | **P0**      |             |
| **SHIFT-05** | **Danh sách cơ sở**     | Tên cơ sở, địa chỉ, tọa độ GPS riêng, bán kính GPS                    | **P0**      |             |
| **SHIFT-06** | **Multi cơ sở**         | 1 công ty có thể có nhiều cơ sở (HN, HCM...)                          | **P0**      |             |

## **4.7. Báo cáo**

| **ID**     | **Tính năng**         | **Mô tả**                                                                      | **Ưu tiên** | **Ghi chú** |
| ---------- | --------------------- | ------------------------------------------------------------------------------ | ----------- | ----------- |
| **RPT-01** | **Tổng hợp tháng**    | Kỳ báo cáo tự động 1/M → cuối tháng, cột: Đúng giờ/Muộn/Vắng/Chưa HT/Tổng công | **P0**      |             |
| **RPT-02** | **Filter**            | Filter theo: phòng ban / nhân viên cụ thể                                      | **P0**      |             |
| **RPT-03** | **Xuất Excel**        | Nút 'Xuất Excel' → file .xlsx đúng định dạng, sẵn nộp kế toán                  | **P0**      |             |
| **RPT-04** | **Chọn kỳ tùy chỉnh** | Chọn ngày bắt đầu / kết thúc bất kỳ                                            | **P1**      |             |
| **RPT-05** | **Báo cáo OT**        | Tổng giờ làm thêm so với ca tiêu chuẩn                                         | **P2**      |             |
| **RPT-06** | **Dashboard chart**   | Biểu đồ cột/đường theo tháng cho Director                                      | **P2**      |             |

## **4.8. Cài đặt hệ thống**

| **ID**     | **Tính năng**         | **Mô tả**                                                          | **Ưu tiên** | **Ghi chú** |
| ---------- | --------------------- | ------------------------------------------------------------------ | ----------- | ----------- |
| **SET-01** | **Thông tin công ty** | Tên, địa chỉ, logo, tọa độ GPS tổng, bán kính GPS mặc định         | **P0**      |             |
| **SET-02** | **Lịch làm mặc định** | Giờ vào/ra / cho phép trễ / ngày làm việc - áp dụng khi tạo ca mới | **P0**      |             |
| **SET-03** | **Upload logo**       | Logo hiển thị trên sidebar và kiosk                                | **P1**      |             |
| **SET-04** | **Cấu hình email**    | SMTP để gửi thông báo, reset password                              | **P1**      |             |
| **SET-05** | **Timezone**          | Cấu hình múi giờ (mặc định UTC+7)                                  | **P0**      |             |

## **4.9. Quản lý Thiết bị (Device Management)**

Đây là tính năng CỐT LÕI phân biệt Fuwa AMS với HR software thông thường. Cần làm đầy đủ trước khi demo cho Megatech.

| **ID**     | **Tính năng**          | **Mô tả**                                                                        | **Ưu tiên** | **Ghi chú**      |
| ---------- | ---------------------- | -------------------------------------------------------------------------------- | ----------- | ---------------- |
| **DEV-01** | **Danh sách thiết bị** | Table: tên / IP:Port / Serial Number / Trạng thái Online/Offline / Lần sync cuối | **P0**      |                  |
| **DEV-02** | **Thêm thiết bị**      | Form: tên, IP, port, serial, password ZKTeco, gán cho cơ sở                      | **P0**      |                  |
| **DEV-03** | **Nhận push event**    | API endpoint nhận check-in/out event từ ZKTeco (Push SDK/ADMS)                   | **P0**      | Core integration |
| **DEV-04** | **Ping thiết bị**      | Nút ping kiểm tra kết nối, hiển thị latency                                      | **P0**      |                  |
| **DEV-05** | **Sync nhân viên**     | Push danh sách nhân viên + enrollment data lên thiết bị                          | **P0**      |                  |
| **DEV-06** | **Sync thời gian**     | Đồng bộ đồng hồ server → thiết bị                                                | **P0**      |                  |
| **DEV-07** | **Event log**          | Xem raw log event từng thiết bị để debug                                         | **P1**      |                  |
| **DEV-08** | **Alert offline**      | Gửi alert khi thiết bị offline quá N phút (cấu hình được)                        | **P1**      |                  |
| **DEV-09** | **Enrollment**         | Ghi vân tay/khuôn mặt từ web (gọi command xuống thiết bị)                        | **P2**      |                  |

## **4.10. Màn hình Kiosk (Bảo vệ tại cổng)**

Màn hình riêng tại /kiosk - không dùng admin UI. Token đặc biệt, không timeout, tối ưu cho tablet 24/7.

| **ID**       | **Tính năng**          | **Mô tả**                                                             | **Ưu tiên** | **Ghi chú** |
| ------------ | ---------------------- | --------------------------------------------------------------------- | ----------- | ----------- |
| **KIOSK-01** | **Hiển thị real-time** | List check-in gần nhất, auto-refresh 5 giây                           | **P0**      |             |
| **KIOSK-02** | **Kết quả check-in**   | Hiển thị: ảnh NV / tên / bộ phận / giờ / trạng thái ĐG/Muộn           | **P0**      |             |
| **KIOSK-03** | **Cảnh báo blacklist** | Banner đỏ nổi bật nếu NV trong danh sách cần chú ý                    | **P0**      |             |
| **KIOSK-04** | **Đăng ký thủ công**   | Bảo vệ nhập thông tin khách/NV quên thẻ - 3 field: tên, CCCD, biển số | **P0**      |             |
| **KIOSK-05** | **Đồng hồ thực**       | Hiển thị giờ hiện tại góc trên                                        | **P0**      |             |
| **KIOSK-06** | **Setup token 1 lần**  | IT admin setup token lưu vào cookie 1 năm, bảo vệ không cần login lại | **P0**      |             |
| **KIOSK-07** | **Tên công ty + logo** | Hiển thị thông tin công ty từ cài đặt                                 | **P1**      |             |

## **4.11. Chấm công Remote (GPS)**

| **ID**     | **Tính năng**       | **Mô tả**                                                          | **Ưu tiên** | **Ghi chú** |
| ---------- | ------------------- | ------------------------------------------------------------------ | ----------- | ----------- |
| **GPS-01** | **Check-in remote** | NV submit GPS location từ mobile browser, hệ thống xác nhận tọa độ | **P0**      |             |
| **GPS-02** | **Xác thực tọa độ** | So sánh tọa độ NV với tọa độ cơ sở ± bán kính GPS (cấu hình được)  | **P0**      |             |
| **GPS-03** | **Gắn cờ Remote**   | Bản ghi chấm công loại 'Remote' hiển thị khác với 'Onsite'         | **P0**      |             |
| **GPS-04** | **Giới hạn remote** | Toggle per nhân viên: có/không được phép remote                    | **P0**      |             |
| **GPS-05** | **Map preview**     | Hiển thị pin tọa độ trên bản đồ mini khi xem chi tiết              | **P2**      |             |

# **5\. YÊU CẦU PHI CHỨC NĂNG (NFR)**

## **5.1. Hiệu năng**

- API response time < 500ms cho 95% request với 50 concurrent users
- Dashboard load time < 2 giây
- Kiosk screen refresh 5 giây không gây lag visible
- Xử lý push event từ ZKTeco < 200ms (không block queue)

## **5.2. Bảo mật**

- JWT token, refresh token rotation, blacklist khi logout
- HTTPS bắt buộc (Let's Encrypt hoặc self-signed cho LAN)
- Password hash bcrypt, không lưu plain text
- API rate limiting: 100 req/phút per IP
- Log tất cả thao tác sửa/xóa dữ liệu chấm công (audit trail)
- Kiosk token khác JWT thông thường, scope giới hạn chỉ đọc

## **5.3. Khả dụng & Tin cậy**

- Uptime target: 99% (cho phép tối đa ~7 giờ downtime/tháng)
- Khi backend down, thiết bị ZKTeco vẫn ghi log offline, sync khi khôi phục
- Database backup tự động 2 lần/ngày, giữ 30 ngày
- Graceful error handling - không hiển thị stack trace ra user

## **5.4. Khả năng mở rộng**

- Thiết kế để hỗ trợ tối thiểu 500 nhân viên / 10 thiết bị trên 1 installation
- Multi-cơ sở: tối thiểu 10 cơ sở khác nhau
- Feature flags theo .env: ENABLE_GPS, ENABLE_KIOSK, ENABLE_DEVICE_MGMT
- API thiết kế RESTful chuẩn, sẵn sàng cho mobile app Phase 2

## **5.5. Khả năng vận hành**

- Docker Compose: deploy bằng 3 lệnh, không cần kiến thức DevOps
- Environment variables qua file .env, không hardcode
- Health check endpoint: GET /health trả về status services
- Logging structured (JSON) để dễ query khi debug

# **6\. QUY TẮC NGHIỆP VỤ (BUSINESS RULES)**

## **6.1. Quy tắc xác định trạng thái chấm công**

| **Trạng thái**    | **Điều kiện**                                                                      |
| ----------------- | ---------------------------------------------------------------------------------- |
| **Đúng giờ**      | Giờ vào ≤ (Giờ vào ca + Cho phép trễ). Ví dụ: ca 08:30, trễ 10p → check-in ≤ 08:40 |
| **Muộn**          | Giờ vào > (Giờ vào ca + Cho phép trễ)                                              |
| **Vắng**          | Không có bản ghi check-in vào cuối ngày làm việc                                   |
| **Chưa hoàn tất** | Có check-in nhưng chưa có check-out (cuối ngày)                                    |
| **Chấm tay**      | Bản ghi được HR/Director thêm thủ công vào hệ thống                                |

## **6.2. Quy tắc chấm công**

- 1 nhân viên chỉ có 1 bản ghi chấm công / ngày / ca
- Check-in lần đầu trong ngày = giờ vào; check-in cuối cùng = giờ ra
- Chấm công remote chỉ cho phép nếu flag remote của nhân viên = true
- GPS validation: khoảng cách từ tọa độ NV đến tọa độ cơ sở gần nhất ≤ bán kính GPS
- Nếu NV thuộc nhiều cơ sở: validate với cơ sở được gán chính
- Thiết bị push event với user_id → hệ thống map với device_user_id trong bảng employees

## **6.3. Quy tắc phân quyền**

| **Hành động**              | **Được phép bởi**                         |
| -------------------------- | ----------------------------------------- |
| Xem chấm công toàn công ty | DIRECTOR, HR                              |
| Xem chấm công cá nhân      | EMPLOYEE (chỉ xem của mình), HR, DIRECTOR |
| Thêm/sửa bản ghi chấm công | HR, DIRECTOR                              |
| Quản lý nhân viên          | HR, DIRECTOR                              |
| Cài đặt hệ thống           | DIRECTOR                                  |
| Quản lý thiết bị           | DIRECTOR, HR                              |
| Màn hình kiosk             | GUARD (token đặc biệt)                    |
| Xóa nhân viên              | DIRECTOR                                  |

# **7\. NGOÀI PHẠM VI PHASE 1 (OUT OF SCOPE)**

Các tính năng dưới đây sẽ KHÔNG có trong Phase 1. Liệt kê rõ để tránh scope creep và hiểu lầm với Megatech.

| **Tính năng**                           | **Lý do dời sang Phase 2**                               |
| --------------------------------------- | -------------------------------------------------------- |
| Mobile App (iOS/Android)                | Cần validation web trước, React Native phase 2           |
| AI Camera / Face recognition            | ZKTeco xử lý phần này ở firmware, không cần build lại    |
| Multi-tenant SaaS                       | On-premise trước để đơn giản, SaaS phase 3               |
| Tính lương / Payroll                    | Ngoài scope chấm công, cần tích hợp với phần mềm kế toán |
| Quản lý đơn nghỉ phép                   | Cần workflow phức tạp, phase 2                           |
| Chatbot / Zalo OA integration           | Phase 2 sau khi core ổn định                             |
| Dashboard biểu đồ nâng cao              | Table data đủ cho phase 1, chart phase 2                 |
| Import/Export nhân viên hàng loạt       | Manual nhập ổn với < 100 NV                              |
| Workflow giải trình vắng/muộn           | Phase 2, cần thiết kế approval flow                      |
| SSO / Active Directory                  | Phase 2 theo yêu cầu enterprise                          |
| Hỗ trợ thiết bị khác (Hikvision, Dahua) | Chỉ ZKTeco SenseFace 4A trong phase 1                    |

# **8\. TIÊU CHÍ NGHIỆM THU (ACCEPTANCE CRITERIA)**

Phase 1 được coi là hoàn thành khi ĐẦY ĐỦ các tiêu chí P0 dưới đây được verify bởi đại diện Megatech:

| **STT** | **Tiêu chí**                                      | **Kết quả mong đợi**                              |
| ------- | ------------------------------------------------- | ------------------------------------------------- |
| 1       | Thiết bị ZKTeco ghi nhận check-in                 | Trong 3 giây, bản ghi xuất hiện trên Dashboard    |
| 2       | Chấm công đúng giờ → trạng thái Đúng giờ          | Badge xanh, tính vào cột 'Đúng giờ' báo cáo       |
| 3       | Chấm công sau giờ cho phép → trạng thái Muộn      | Badge vàng, tính vào cột 'Muộn' báo cáo           |
| 4       | Cuối ngày không check-in → trạng thái Vắng        | Badge đỏ, tính vào cột 'Vắng' báo cáo             |
| 5       | Chấm công remote: tọa độ đúng                     | Accept, ghi loại = Remote                         |
| 6       | Chấm công remote: tọa độ sai                      | Từ chối, hiển thị thông báo lỗi rõ ràng           |
| 7       | Báo cáo tháng: tổng hợp chính xác                 | Số liệu khớp với lịch chấm công, xuất Excel OK    |
| 8       | Màn hình kiosk: không logout sau 8 giờ            | Token còn hiệu lực, màn hình hiển thị bình thường |
| 9       | Phân quyền: EMPLOYEE không xem dữ liệu người khác | API trả về 403, không có dữ liệu rò rỉ            |
| 10      | Deploy từ zero trên server mới ≤ 30 phút          | Theo SOP, không cần can thiệp developer           |

# **9\. MILESTONES & DELIVERABLES**

| **Milestone** | **Nội dung**                               | **Deliverable**                        | **Timeline (ước tính)** |
| ------------- | ------------------------------------------ | -------------------------------------- | ----------------------- |
| **M1**        | Foundation: Auth + Employee + Shift CRUD   | Backend API + DB Schema hoàn chỉnh     | Tuần 1-2                |
| **M2**        | Hardware: ZKTeco integration + Device Mgmt | Push event nhận được, device dashboard | Tuần 3-4                |
| **M3**        | Core UI: Dashboard + Calendar + Log        | Web app P0 features hoàn chỉnh         | Tuần 5-6                |
| **M4**        | Report + Kiosk + GPS remote                | Xuất Excel, kiosk screen, GPS check    | Tuần 7-8                |
| **M5**        | UAT + Fix bugs + Deploy SOP                | Megatech sign-off, tài liệu bàn giao   | Tuần 9-10               |

## **Chữ ký xác nhận**

| Đại diện phát triển Nguyễn Phan Anh Minh PM & Dev Lead Ngày: \_**/\_**/2026 | Đại diện Megatech \_**\_**\_**\_**\_**\_**\_\_\_\_ Chức vụ: \_**\_**\_**\_** Ngày: \_**/\_**/2026 |
| --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
# Handoff: Website chấm công tích hợp ZKTeco (Fuwa)

## Overview
Hệ thống web quản lý chấm công cho công ty Fuwa, tích hợp với máy chấm công phần cứng (ZKTeco / thiết bị tương thích ZKTeco protocol). Gồm 2 mặt: (1) trang quản trị admin (sidebar + các module), (2) màn hình Kiosk độc lập cho bảo vệ/lễ tân dùng để chấm công tại chỗ.

## Về các file design
Các file trong bộ này là **thiết kế tham khảo viết bằng HTML** (prototype) — thể hiện giao diện, layout, nội dung mẫu và hành vi tương tác dự kiến, **không phải code production để copy thẳng**. Nhiệm vụ là **tái tạo lại thiết kế này trong codebase thực tế** (Next.js/React, Vue, hoặc framework bạn chọn) — nối với backend thật và thiết bị ZKTeco thật, dùng thư viện/pattern đã có trong dự án (nếu có).

## Độ chi tiết (Fidelity)
**Hi-fi**: màu sắc, khoảng cách, typography, layout trong file đã là bản cuối, hãy tái tạo pixel-gần-đúng. Dữ liệu là dữ liệu mẫu (mock) — cần thay bằng dữ liệu thật từ backend/API và thiết bị ZKTeco.

## Kiến trúc & tích hợp phần cứng (quan trọng — chưa có trong prototype, cần dev tự làm)
Prototype chỉ demo UI bằng dữ liệu giả lập trong bộ nhớ trình duyệt (không có backend thật). Khi code thật:
- Cần 1 **service/adapter kết nối máy chấm công ZKTeco** (qua SDK/TCP protocol chuẩn ZKTeco, cổng mặc định 4370) để: kéo log chấm công (`Device Logs`), đẩy danh sách nhân viên xuống máy (`Sync Employee`), đồng bộ giờ (`Time Sync`), enroll khuôn mặt/vân tay, mở cửa (`Open Door`), restart thiết bị.
- Nên có backend trung gian (Node.js/Python) polling hoặc nhận webhook từ thiết bị, ghi vào DB, rồi web admin đọc từ DB — không gọi thẳng thiết bị từ trình duyệt.
- **Mã nhân viên** (employee code) trong form Nhân viên phải khớp với **Device ID/User ID** trên máy ZKTeco để map log chấm công về đúng người.
- **Số thẻ / Fingerprint ID** dùng để đối chiếu khi máy chấm bằng thẻ RFID hoặc vân tay.
- **Ảnh khuôn mặt** dùng cho enroll face recognition — cần upload lên thiết bị hỗ trợ face (qua SDK) khi thêm/sửa nhân viên.
- Trang **Kiosk (`/kiosk`)** trong thiết kế hiện chỉ nhận mã nhân viên gõ tay (demo); bản thật nên nhận sự kiện check-in/out đẩy trực tiếp từ thiết bị (qua backend), Kiosk chỉ là màn hình hiển thị trạng thái/tự phục vụ, không cần đăng nhập admin.

## Danh sách màn hình

### 1. Tổng quan (Dashboard) — tab mặc định
- 4 thẻ KPI: Tổng nhân viên, Đúng giờ hôm nay, Đi muộn hôm nay, Làm remote hôm nay (grid 4 cột, thẻ bo góc 14px, border `#E7EAF2`, nền trắng).
- Bảng "Chấm công hôm nay" (preview 6 dòng, avatar tròn initials nền `#EAF1FF` chữ `#2E6FF2`) + link "Xem tất cả" sang tab Chấm công.
- "Nhân sự theo phòng ban": progress bar ngang theo % mỗi phòng ban.
- "Ca làm đang áp dụng": grid 4 thẻ ca với khung giờ + số nhân viên.

### 2. Lịch chấm công
- Bộ lọc: Phòng ban / Ca làm / Nhân viên.
- Bảng lịch tháng dạng grid: cột đầu tên NV, 30 cột ngày, mỗi ô là badge trạng thái (ĐG/M/V/!/T) màu theo `STATUS_META`.
- Click vào ô "Vắng" hoặc "Chưa hoàn tất" (!) mở **modal giải trình** (workflow bên dưới). Ô đã có giải trình có chấm xanh nhỏ góc phải trên.
- Legend màu ở trên bảng.

### 3. Chấm công (theo ngày)
- Bộ lọc: Ngày / Phòng ban / Ca làm / Trạng thái.
- Bảng: Nhân viên, Phòng ban, Ca, Giờ vào, Giờ ra, Trạng thái (badge màu), Loại (Onsite/Remote — Remote có link "📍 Vị trí" mở modal bản đồ mock hiện lat/lng).

### 4. Nhân viên
- Bộ lọc: tìm kiếm, phòng ban, ca, vai trò.
- Bảng danh sách + nút "+ Thêm nhân viên" mở modal.
- **Modal thêm/sửa nhân viên** (field quan trọng cho tích hợp phần cứng):
  - Ảnh đại diện (placeholder tròn) — "Tải ảnh khuôn mặt" dùng cho face recognition
  - Họ tên
  - **Mã nhân viên (Device ID)** — text field, map với ID trên máy ZKTeco
  - **Số thẻ / Fingerprint ID** — text field
  - Phòng ban, Ca làm, Cơ sở (select)
  - Vai trò (Employee/HR), Chức danh
  - Checkbox "Cho phép chấm công remote"
- Director (role DIRECTOR) không cho sửa/xoá trong bảng.

### 5. Ca làm, Phòng ban & Cơ sở
- 3 sub-tab dạng pill switcher.
- Mỗi tab: form tạo/sửa ở trên, bảng danh sách bên dưới với nút Sửa / Ngừng-Kích hoạt.
- Ca làm: tên, giờ vào/ra, phút cho phép trễ, chip chọn ngày trong tuần (T2–CN), checkbox ca mặc định.
- Cơ sở: tên, địa chỉ, lat/lng, bán kính GPS (m), checkbox mặc định.

### 6. Thiết bị (Devices) — mới
Sub-tab ngang: **Device List / Device Health / Device Logs / Sync Center / Firmware / License**.
- **Device List**: form thêm/sửa (tên, loại thiết bị — dropdown 8 loại: Attendance Machine, Face Camera, QR Scanner, RFID, Barrier, AI Camera, ANPR, PLC — IP, Port) + bảng (Tên, Loại, IP:Port, Trạng thái Online/Offline có chấm màu, Firmware, lần đồng bộ cuối, nút Đồng bộ/Sửa/Xoá).
- **Device Health**: chọn thiết bị → 4 thẻ metric (Camera %, Memory %, CPU %, Temperature °C) với progress bar màu.
- **Device Logs**: bảng log sự kiện (Giờ, Nhân viên, Sự kiện — VD "Face Success"/"Card Swipe"/"Unknown Face", Thiết bị, Kết quả thành công/thất bại).
- **Sync Center**: 2 khối — (a) nút hành động Sync Employee / Download Logs / Clear Logs / Restart Device / Time Sync / Open Door; (b) sơ đồ Face Enrollment flow: Employee → Upload Face → Sync → Success, có nút chạy demo.
- **Firmware**: bảng thiết bị + phiên bản hiện tại/mới nhất + nút cập nhật.
- **License**: thẻ thông tin license (mã, gói, hạn dùng, trạng thái) + nút gia hạn.
- Link "🖥️ Mở màn hình Kiosk" mở `/kiosk` ở tab mới.
- Badge đỏ đếm số thiết bị offline ở tiêu đề trang.

### 7. Báo cáo
- 3 sub-tab: **Tổng hợp** (bảng Đúng giờ/Muộn/Vắng/Chưa hoàn tất/Tổng công theo nhân viên), **Overtime** (số ngày OT + tổng giờ OT theo nhân viên), **Theo phòng ban** (thẻ card mỗi phòng ban với breakdown đúng giờ/muộn/vắng).
- Nút "Xuất PDF" và "Xuất Excel" ở góc trên phải.

### 8. Cài đặt
- Thông tin công ty: logo, tên, địa chỉ, lat/lng, bán kính GPS.
- Lịch làm việc mặc định: giờ vào/ra, phút trễ cho phép, chip chọn ngày làm việc.

### 9. Notification bell (toàn cục)
- Icon chuông góc trên phải mọi trang, badge đỏ đếm số cảnh báo.
- Dropdown liệt kê: nhân viên vắng chưa giải trình hôm nay, thiết bị offline, nhân viên đi muộn vượt ngưỡng. Tính động từ dữ liệu (không hard-code).

### 10. Workflow giải trình (Explanation)
- Trigger: click ô "Vắng" hoặc "Chưa hoàn tất" trong Lịch chấm công.
- Modal: hiển thị tên NV + ngày + trạng thái, textarea nhập lý do.
- Nhân viên bấm "Nộp giải trình" → trạng thái chuyển `pending`, hiện banner vàng "Chờ HR/Director duyệt".
- Khi đang `pending`, hiện thêm nút "Từ chối" (đỏ) và "Duyệt (HR)" (xanh) — dành cho role HR/Director. Duyệt → đổi badge ô lịch sang mã "T" (chấm tay, xanh dương).

### 11. Kiosk screen (`Kiosk_Screen.dc.html`) — route riêng `/kiosk`
- Nền tối `#0B1220`, đồng hồ realtime lớn giữa màn hình, vòng tròn icon mặt người đổi màu theo trạng thái (chờ/thành công xanh/thất bại đỏ).
- Input nhập mã nhân viên + 2 nút lớn "Chấm công VÀO" (xanh lá) / "Chấm công RA" (xanh dương).
- Không có nav, không có đăng nhập admin — thiết kế cho màn hình cảm ứng/màn hình gắn tại cửa, bảo vệ dùng.
- Bản thật: input gõ tay chỉ là fallback; luồng chính nên nhận sự kiện đẩy từ thiết bị ZKTeco qua backend/WebSocket để hiện kết quả real-time.

## Design tokens
- Nền trang: `#F5F7FB`. Thẻ/card: nền `#FFFFFF`, border `#E7EAF2`, border-radius `14px`.
- Màu chữ chính: `#151B29`. Chữ phụ: `#8A93A6` / `#4B5563`.
- Màu thương hiệu (accent): `#2E6FF2` (xanh dương), nền nhạt `#EAF1FF`.
- Trạng thái: Đúng giờ `#16A34A`/`#DCFCE7`; Muộn `#B45309`/`#FEF9C3`; Vắng `#DC2626`/`#FEE2E2`; Chưa hoàn tất `#64748B`/`#F1F5F9`; Chấm tay `#2563EB`/`#DBEAFE`.
- Font: Inter (400/500/600/700/800), toàn bộ site.
- Sidebar: rộng 240px cố định, nền trắng, item active nền `#EAF1FF` chữ `#2E6FF2` weight 700.
- Input/select: border `#E1E5EE`, radius 8px, padding 9px 10px, focus ring `rgba(46,111,242,0.12)`.
- Button chính: nền `#2E6FF2` chữ trắng, radius 8px, weight 600.

## Assets
Không có ảnh/icon ngoài — toàn bộ icon là SVG inline vẽ tay (stroke-based, 1.6–1.8px). Avatar là placeholder chữ cái đầu (initials), ảnh nhân viên/logo là khung dashed chờ upload.

## Files trong bộ này
- `Admin_Web.dc.html` — nguồn thiết kế trang quản trị (Design Component gốc, có toàn bộ logic/state demo).
- `Kiosk_Screen.dc.html` — nguồn thiết kế màn hình Kiosk.
- `Admin_Web_Standalone.html` — bản gộp 1 file, mở trực tiếp bằng trình duyệt để xem nhanh không cần server (dùng để xem, không phải để nhúng vào codebase).

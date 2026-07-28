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

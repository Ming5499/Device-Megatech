# DEV-09 — Checklist test trên máy ZKTeco SenseFace 4A thật

**Mục đích:** DEV-09 (đăng ký vân tay/khuôn mặt từ web) đã code xong và merge vào `master`, nhưng cú pháp lệnh ADMS (`STARTENROLL`) và định dạng dữ liệu máy đẩy về (`table=FP`/`table=FACE`) **chưa từng được xác minh trên phần cứng thật** — xem `docs/decisions.md` (mục `[2026-07-25] [backend, devices]`). File này là checklist để tự test lại khi có máy thật, không phải tài liệu thiết kế — đọc `docs/superpowers/specs/2026-07-25-biometric-enrollment-design.md` và `docs/superpowers/plans/2026-07-25-biometric-enrollment.md` nếu cần hiểu lại thiết kế/code.

**Trạng thái sau khi test xong**: cập nhật lại mục đã ghi trong `docs/decisions.md` (xem Bước 6 bên dưới) — dù kết quả đúng hay sai với giả định ban đầu, đều cần ghi lại.

---

## 0. Chuẩn bị trước khi test

- [ ] Đảm bảo backend Fuwa AMS đang chạy và **máy ZKTeco kết nối được tới nó qua mạng** (cùng LAN, hoặc máy trỏ ra IP/domain public của server nếu server chạy ở xa). Cổng mặc định backend: `8000` (`docker-compose.yml`).
- [ ] Trên máy ZKTeco: vào **Cài đặt kết nối (Comm.) → Giao thức giao tiếp** — đảm bảo đang set **ADMS**, KHÔNG phải "Giao thức PUSH" (ảnh chụp máy demo trước đó đang ở chế độ Push — phải đổi lại nếu máy thật cũng đang ở chế độ này, xem `docs/zkteco/zkteco_attendance/*.jpg` để nhớ lại giao diện menu).
- [ ] Trong cùng màn hình cài đặt: nhập đúng **IP máy chủ** + **Cổng** trỏ về Fuwa AMS backend.
- [ ] Xác nhận thiết bị đã được đăng ký trong Fuwa AMS (`Thiết bị` trên web) — có `serial_number` khớp đúng serial thật của máy (xem `docs/zkteco/zkteco_attendance/d83b63fc-...jpg` để nhớ serial của máy demo: `PYA8252900147` — máy thật của bạn có thể khác).
- [ ] Chọn/tạo 1 nhân viên test có `device_user_id` (PIN) — nếu chưa có, sửa qua trang Nhân viên (field "Mã nhân viên (Device ID)"). PIN này phải khớp với PIN thật trên máy (đồng bộ qua nút "Đồng bộ NV" ở trang Thiết bị nếu nhân viên chưa có trên máy).

## 1. Xác nhận handshake đã yêu cầu đúng loại dữ liệu

Máy gọi `GET /iclock/cdata` mỗi khi kết nối/heartbeat. Sau DEV-09, response phải chứa dòng:

```
TransFlag=TransData AttLog EnrollFP FACE
```

- [ ] Xem log backend (hoặc bắt request tạm thời) khi máy handshake — xác nhận dòng `TransFlag` đúng như trên. Nếu máy không tự động gửi lại (do đã cache config từ trước), thử khởi động lại máy hoặc rút mạng/cắm lại để buộc handshake mới.

## 2. Test luồng gửi lệnh (web → máy)

- [ ] Vào trang **Nhân viên**, chọn nhân viên test (đã có `device_user_id`) → bấm **"Đăng ký sinh trắc học"** → chọn loại **Vân tay** → chọn đúng thiết bị test → **Gửi lệnh**.
- [ ] Kiểm tra DB: bảng `device_commands` phải có 1 dòng mới, `status='pending'`, `command_text` đúng định dạng:
  ```sql
  SELECT command_text, status FROM device_commands ORDER BY created_at DESC LIMIT 1;
  -- kỳ vọng: STARTENROLL PIN=<pin của NV>&BACKUPNUM=1   (vân tay)
  -- hoặc:    STARTENROLL PIN=<pin của NV>&BACKUPNUM=50  (khuôn mặt)
  ```
- [ ] Đợi máy poll `GET /iclock/getrequest` lần tiếp theo (máy poll định kỳ, thường vài giây tới vài chục giây tùy cấu hình `Delay`) — xác nhận `device_commands.status` chuyển từ `pending` → `sent`.
- [ ] **Điểm cần quan sát kỹ nhất**: sau khi máy nhận lệnh, **màn hình máy có tự chuyển sang chế độ đăng ký vân tay cho đúng PIN đó không?**
  - Nếu **CÓ** → cú pháp `STARTENROLL PIN=...&BACKUPNUM=1` đúng, tiếp tục Bước 3.
  - Nếu **KHÔNG** → cú pháp lệnh sai với firmware máy này. Cần tra lại tài liệu ADMS chính thức của ZKTeco (hoặc bắt gói tin từ phần mềm ZKBio Time/ZKAccess chính hãng khi họ enrollment từ xa, nếu có phần mềm đó để so sánh) để tìm đúng cú pháp, rồi sửa 1 chỗ duy nhất: `backend/app/services/device_service.py`, hàm `start_biometric_enrollment` (dòng build `command_text`) — không cần đổi gì khác.

## 3. Test luồng nhận kết quả (máy → web)

- [ ] Nếu Bước 2 máy đã vào chế độ đăng ký: **thực hiện quét vân tay theo hướng dẫn trên màn hình máy** (thường quét 3 lần để lấy mẫu).
- [ ] Sau khi máy báo "Đăng ký thành công" trên màn hình, xem máy có gọi `POST /iclock/cdata?table=FP` không (bắt log backend, hoặc thêm tạm 1 dòng `print(body)`/log trong `_handle_biometric_enrollment_push` ở `backend/app/api/webhook.py` để in ra **toàn bộ nội dung dòng dữ liệu thật** — đây là thông tin quý nhất của lần test này, dù luồng có lỗi hay không cũng nên ghi lại định dạng thật để đối chiếu).
- [ ] Kiểm tra DB nhân viên:
  ```sql
  SELECT fingerprint_enrolled_at, face_enrolled_at FROM employees WHERE device_user_id = '<pin>';
  ```
  Kỳ vọng `fingerprint_enrolled_at` có giá trị (không NULL) sau khi đăng ký vân tay thành công.
- [ ] Nếu field vẫn NULL dù máy đã báo đăng ký thành công trên màn hình → xem lại dòng dữ liệu thật đã log ở trên:
  - Field đầu tiên (trước tab đầu tiên) có đúng là PIN không? Nếu máy gửi PIN ở vị trí khác (không phải field đầu) → sửa `_handle_biometric_enrollment_push` trong `backend/app/api/webhook.py` để lấy đúng field/index.
  - `table` param có đúng là `FP` (không phải `Fingerprint`/`FP_TEMPLATE`/tên khác) không? Nếu khác → sửa điều kiện `if table in ("FP", "FACE")` trong `receive_attlog` (cùng file) cho khớp tên thật.
- [ ] Lặp lại toàn bộ Bước 2-3 cho **khuôn mặt** (`BACKUPNUM=50`, `table=FACE`) — cú pháp khuôn mặt nhiều khả năng khác vân tay hơn (ít chuẩn hóa hơn trong tài liệu cộng đồng), cần test riêng, đừng giả định giống vân tay chỉ vì vân tay đã đúng.

## 4. Test hiển thị trên web

- [ ] Sau khi backend đã ghi nhận `fingerprint_enrolled_at`/`face_enrolled_at`, tải lại trang **Nhân viên** — xác nhận badge **"Vân tay ✓"** / **"Khuôn mặt ✓"** hiện đúng ở dòng nhân viên vừa test.

## 5. Test các trường hợp lỗi (nhanh, không cần máy thật)

Những trường hợp này đã có test tự động (`backend/tests/test_employees.py`, `backend/tests/test_webhook.py`) — chỉ cần chạy lại để chắc chắn chưa ai vô tình sửa hỏng:

```bash
cd backend && .venv312/Scripts/python.exe -m pytest -v -k "enroll_biometric or fp_push or face_push or transflag"
```

## 6. Sau khi test xong — ghi lại kết quả

Dù kết quả đúng hết hay có chỗ phải sửa, **luôn cập nhật lại** `docs/decisions.md`:

- Nếu mọi thứ đúng như giả định ban đầu: thêm 1 dòng follow-up ngắn vào cuối mục `[2026-07-25] [backend, devices]` xác nhận đã test trên máy thật (model, ngày test) và cú pháp đúng như tài liệu.
- Nếu có chỗ sai phải sửa (cú pháp lệnh, tên `table`, vị trí field PIN...): ghi decision mới theo đúng format `[YYYY-MM-DD] [backend, devices] Gap: ... → Decision: ...` mô tả cú pháp/định dạng thật đã xác minh, để lần sau không ai phải đoán lại.
- Nếu cả 2 mục đã sửa (`BIOMETRIC_BACKUPNUM`, tên `table`, vị trí PIN) đều đúng ngay lần đầu: có thể xoá comment "chưa verify" ở `backend/app/services/device_service.py` (gần `command_text = f"STARTENROLL..."`) và docstring tương ứng trong `_handle_biometric_enrollment_push` (`backend/app/api/webhook.py`) — không bắt buộc, nhưng giúp code sạch hơn khi rủi ro đã được xác nhận là không còn.

# Decisions Log

Ghi lại quyết định xử lý gap so với tài liệu gốc.
Claude Code sẽ append vào đây khi gặp gap trong quá trình code.

## Format
[YYYY-MM-DD] [module] Gap:  → Decision: 

## Log

[2026-07-18] [attendance] Gap: EMPLOYEE chưa có API xem chấm công cá nhân của chính mình (PRD 6.3 yêu cầu nhưng API_Doc chỉ giới hạn DIRECTOR/HR cho /api/attendance/calendar và /api/attendance/daily). → Decision: Cho phép EMPLOYEE gọi 2 endpoint này với 'me' scope — tự động filter theo emp_id = chính họ (không cần truyền param); nếu EMPLOYEE truyền emp_id của người khác thì trả 403.

[2026-07-18] [kiosk] Gap: KIOSK-04 (đăng ký thủ công tại kiosk) chưa có bảng lưu dữ liệu trong ERD, không phân biệt "NV quên thẻ" vs "khách vãng lai". → Decision: Tách 2 luồng riêng. (a) Khách vãng lai: thêm bảng mới `visitor_logs` (visitor_name, id_number, vehicle_plate, purpose, device_id, logged_at) — không tạo attendance_record. (b) NV quên thẻ: bảo vệ chọn NV từ danh sách trên kiosk UI, gọi API tạo attendance_record type=manual, xác thực bằng kiosk_token (không phải JWT).

[2026-07-18] [kiosk] Gap: KIOSK-03 "cảnh báo blacklist" không được PRD định nghĩa rõ. → Decision: Cắt khỏi scope Phase 1. Chuyển sang Phase 2 khi có yêu cầu nghiệp vụ cụ thể từ Megatech.

[2026-07-18] [employees, settings] Gap: EMP-07 (ảnh đại diện) và SET-03 (logo) đã có cột photo_url/logo_url nhưng chưa có API upload. → Decision: Thêm POST /api/employees/{id}/photo và POST /api/settings/logo (multipart/form-data), lưu vào Docker volume /uploads, giới hạn 2MB/file, chỉ nhận jpg/png, resize ~400x400px ở backend trước khi lưu.

[2026-07-18] [auth] Gap: AUTH-04 (đổi mật khẩu cá nhân) chưa có endpoint trong API_Doc. → Decision: Thêm PATCH /api/me/password, body {current_password, new_password}, áp dụng cho mọi role (kể cả DIRECTOR/HR tự đổi mật khẩu mình).

[2026-07-18] [attendance] Gap: CAL-05 (click ô lịch xem chi tiết giờ vào/ra, thiết bị) — endpoint calendar hiện tại chỉ trả trạng thái dạng chữ, không có id/chi tiết. → Decision: Sửa /api/attendance/calendar để mỗi ô trả thêm attendance_record id. Thêm endpoint mới GET /api/attendance/{id} trả chi tiết đầy đủ (check_in_time, check_out_time, type, device, note).

[2026-07-18] [reports] Gap: LOG-06 (xuất Excel theo ngày) và RPT-04 (chọn kỳ tùy chỉnh) chưa có API hỗ trợ — report API chỉ nhận month/year. → Decision: Mở rộng GET /api/reports/monthly và /api/reports/monthly/export nhận thêm start_date + end_date (month/year vẫn giữ lại như shortcut tương đương start=đầu tháng/end=cuối tháng). Xuất Excel 1 ngày = gọi với start_date=end_date=ngày đó; không cần endpoint /attendance/daily/export riêng.

[2026-07-18] [employees] Gap: PRD 6.2 viết "Nếu NV thuộc nhiều cơ sở: validate với cơ sở được gán chính", nhưng bảng employees chỉ có 1 FK office_id — không hỗ trợ nhiều cơ sở/nhân viên. → Decision: Đây là diễn đạt thừa/sai sót trong PRD. Mỗi nhân viên chỉ thuộc đúng 1 cơ sở (employees.office_id). GPS validate luôn so với office_id được gán của chính nhân viên đó. Không thêm bảng quan hệ nhiều-nhiều employee↔office trong Phase 1.

[2026-07-18] [attendance, gps] Gap: GPS-01/GPS-02 chỉ mô tả remote check-in, không có remote check-out — NV remote sẽ mãi ở trạng thái "incomplete". → Decision: POST /api/attendance/remote-checkin dùng chung cho cả check-in và check-out, theo logic giống xử lý ATTLOG từ thiết bị: lần gọi đầu tiên trong ngày (cùng ca) = check-in, lần gọi tiếp theo = check-out. Validate GPS ở cả 2 lần gọi.

[2026-07-18] [attendance, jobs] Gap: Không có background job finalize trạng thái cuối ngày (đánh dấu "Vắng" cho NV không check-in, giữ "Chưa hoàn tất" cho NV không check-out) — SAD chỉ liệt kê RQ Scheduler job cho backup. → Decision: Thêm RQ Scheduler job `finalize_daily_attendance` chạy 23:59 theo timezone công ty (Asia/Ho_Chi_Minh): duyệt tất cả NV active có ca làm hôm đó, nếu chưa có attendance_record → tạo record status=absent; nếu có check_in nhưng không có check_out → giữ nguyên status=incomplete.

[2026-07-18] [attendance, jobs] Gap: Ca qua đêm (is_overnight=true, VD 20:00→08:00 hôm sau) — record thuộc ngày nào, và job finalize 23:59 (quyết định phía trên) sẽ đánh giá quá sớm vì ca chưa kết thúc. → Decision: attendance_record.date = ngày nhân viên check-in. Với ca is_overnight=true, job finalize SKIP record đó ở lần chạy 23:59 cùng ngày check-in; finalize thực sự diễn ra ở lần chạy 23:59 của ngày kế tiếp (sau khi ca đã kết thúc thật).

[2026-07-18] [dashboard, devices] Gap: DASH-06 (alert vắng sau 30 phút) và DEV-08 (alert device offline) chưa rõ kênh thông báo, SMTP là P1/tùy chọn. → Decision: Cả 2 alert chỉ hiển thị in-app (banner đỏ trên Dashboard cho NV vắng >30 phút vào ca, badge đỏ trên thiết bị offline >N phút) — không phụ thuộc SMTP, không gửi email cho các alert này.

[2026-07-18] [auth] Gap: AUTH-05 (reset password) — PRD nói gửi email mật khẩu tạm nhưng SET-04 (SMTP) là P1/tùy chọn, chưa rõ fallback khi SMTP chưa cấu hình. → Decision: POST /api/employees/{id}/reset-password luôn trả về mật khẩu tạm trong response JSON {temp_password, emailed: boolean}, không phụ thuộc SMTP. Nếu SMTP đã cấu hình, gửi thêm email cho NV như bước tùy chọn cộng thêm. HR tự báo mật khẩu trực tiếp cho NV khi không có email.

[2026-07-18] [auth, roles] Gap: Vai trò GUARD chưa rõ có tài khoản đăng nhập email/password thật để vào JWT-protected API không. → Decision: GUARD không đăng nhập qua JWT vào admin UI — chỉ là role gắn nhãn cho nhân viên bảo vệ (vẫn có attendance_record chấm công bình thường qua thiết bị như mọi NV khác). Màn hình kiosk luôn xác thực bằng kiosk_token do DIRECTOR cấp, hoàn toàn tách biệt khỏi tài khoản GUARD.

[2026-07-19] [backend, models] Gap: PLAN.md Task 3 (SQLAlchemy models) dùng `mapped_column(Time)`/`mapped_column(TIMESTAMP(timezone=True))` không có `Mapped[...]` annotation cho các cột thời gian (start_time, end_time, created_at, updated_at, expires_at...) — SQLAlchemy 2.0 mặc định suy ra `nullable=True` khi thiếu annotation, trong khi DB khai báo NOT NULL cho toàn bộ 16 cột này trên cả 6 model. Phát hiện khi review Task 3. → Decision: Thêm `nullable=False` tường minh vào `mapped_column(...)` cho các cột NOT NULL tương ứng ở cả 6 model file. Rủi ro thực tế thấp (DB constraint/trigger vẫn chặn insert None) nhưng cần sửa để Pydantic schema/type-checker ở các task sau không suy luận sai kiểu Optional.

[2026-07-19] [backend, testing] Gap: `db_session` fixture trong PLAN.md Task 2 Step 7 (backend/tests/conftest.py) bind AsyncSession thẳng vào 1 connection đang mở transaction rồi rollback ở cuối — nhưng nếu code test/app gọi `await db_session.commit()` (xảy ra ngay từ Task 4 trở đi: login, create_employee...) thì transaction ngoài bị commit thật, dữ liệu rò rỉ chéo giữa các test. Phát hiện khi review Task 2. → Decision: Sửa fixture dùng `AsyncSession(bind=conn, join_transaction_mode="create_savepoint")` (tính năng chuẩn của SQLAlchemy 2.0 cho test isolation) — tự động tạo SAVEPOINT và khởi động lại sau mỗi commit, giữ transaction ngoài nguyên vẹn để rollback cuối cùng. Áp dụng ngay cho Task 2 trước khi Task 3+ dựa vào fixture hỏng.

[2026-07-18] [backend, tooling] Gap: Máy dev không cài Python 3.11 (chỉ có 3.10/3.12), trong khi Global Constraints của PLAN.md yêu cầu Python 3.11+. Phát hiện khi review Task 1 (M1 backend scaffolding). → Decision: Dùng Python 3.12 cho venv dev/test local (thỏa mãn "3.11+"), giữ nguyên `backend/Dockerfile` pin `python:3.11-slim` cho runtime thật — không có code phụ thuộc version giữa 2 môi trường. Không cần cài đúng 3.11 trên máy dev.

[2026-07-18] [departments, offices, shifts] Gap: PRD yêu cầu CRUD đầy đủ cho Ca làm/Phòng ban/Cơ sở (SHIFT-01 đến SHIFT-06, P0) nhưng API_Doc_Fuwa_AMS_v1.0.md chưa từng đặc tả endpoint nào cho 3 resource này (chỉ có Auth/Dashboard/Attendance/Employees/Devices/Reports/Settings/Kiosk). Phát hiện khi viết PLAN.md (implementation plan) M1. → Decision: Thiết kế theo đúng pattern REST đã dùng cho `/api/employees` (envelope chuẩn, `Depends(require_role("DIRECTOR","HR"))`, soft-delete qua `is_active=false` thay vì DELETE thật — nhất quán với nguyên tắc "không hard DELETE" đã ghi trong DB_Schema §1). Endpoint cụ thể: `GET/POST/PATCH /api/departments`, `GET/POST/PATCH /api/offices`, `GET/POST/PATCH /api/shifts` (+ `DELETE` = soft-delete cho cả 3). Ràng buộc nghiệp vụ riêng của `shifts`: khi tạo/sửa 1 shift với `is_default=true`, phải bỏ `is_default` của shift đang là default trước đó trong cùng transaction (enforce cùng lúc với partial unique index `uq_shifts_single_default` ở DB). Chi tiết implementation: xem `docs/PLAN.md` Task 14-16.
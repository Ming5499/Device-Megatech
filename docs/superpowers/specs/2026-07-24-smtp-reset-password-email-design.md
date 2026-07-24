# SMTP config + email reset mật khẩu (SET-04, một phần AUTH-05) — Design

**Ngày:** 2026-07-24
**Trạng thái:** Approved, chờ viết implementation plan

## Bối cảnh

Tiếp tục loạt gap P1/P2 sau khi hoàn thành KIOSK-05/KIOSK-07. `POST /api/employees/{id}/reset-password` (đã có từ 2026-07-18) trả `temp_password` trực tiếp trong response và hardcode `"emailed": false` (`backend/app/api/employees.py:81`) — API_Doc §2.6 đã đặc tả rõ hành vi mong muốn: "Trả về mật khẩu tạm trực tiếp trong response - KHÔNG phụ thuộc SMTP đã cấu hình hay chưa. Nếu SMTP có cấu hình, hệ thống gửi thêm email cho nhân viên như bước cộng thêm." Sub-project này hiện thực hoá đúng phần "bước cộng thêm" đó.

**2 gap phát sinh trong lúc brainstorm, đã chốt:**
- **SMTP config lưu ở đâu?** ERD không có cột SMTP nào trong `companies`. → **Decision:** lưu qua `.env` (giống `DATABASE_URL`/`SECRET_KEY`), không đổi ERD, không cần mã hoá SMTP password trong DB. Không UI-editable qua Settings — IT/deploy cấu hình 1 lần lúc triển khai on-premise.
- **Scope có gồm email lúc tạo NV mới không** (`POST /api/employees`, API_Doc §5.2 cũng ghi "Email sẽ nhận mật khẩu tạm nếu SMTP được cấu hình")? → **Decision:** không, chỉ reset-password. Response mẫu của tạo-NV trong API_Doc không có field `emailed` tương ứng — để sub-project riêng sau nếu cần.

**Ngoài scope của spec này:**
- Email lúc tạo nhân viên mới (`POST /api/employees`) — quyết định ở trên.
- SMTP config qua Settings UI / lưu DB — quyết định ở trên, dùng `.env`.
- Các gap P1/P2 khác còn lại (EMP-08, DASH-06, RPT-06, GPS-05, EMP-09) — sub-project riêng, brainstorm sau.

## 1. Config

**Files:**
- Modify: `backend/app/core/config.py` — thêm vào `Settings`: `smtp_host: str = ""`, `smtp_port: int = 587`, `smtp_user: str = ""`, `smtp_password: str = ""`, `smtp_from: str = ""`, `smtp_use_tls: bool = True`. Tất cả optional, rỗng mặc định — không phá config hiện tại.
- Modify: `backend/.env.example` — thêm 6 dòng tương ứng (giá trị rỗng/mẫu, comment giải thích optional).

## 2. Email client mới — infra layer, không business logic

**Files:**
- Create: `backend/app/core/email_client.py`.
- Test: `backend/tests/test_email_client.py`.

**Interfaces:**
- Produces: `email_client.is_configured() -> bool` — `True` khi cả `settings.smtp_host` và `settings.smtp_from` đều khác rỗng.
- Produces: `email_client.send_email(to: str, subject: str, body: str) -> bool` — dùng `smtplib` (stdlib, không thêm dependency). Kết nối/gửi qua `smtplib.SMTP(host, port)`, `starttls()` nếu `smtp_use_tls`, `login()` nếu có `smtp_user`/`smtp_password`, gửi bằng `email.message.EmailMessage`. **Bọc toàn bộ trong `try/except Exception`, không bao giờ raise** — lỗi kết nối/auth/bất kỳ gì đều trả `False`. Đây là nguyên tắc bắt buộc theo API_Doc §2.6.

## 3. Wire vào reset password

**Files:**
- Modify: `backend/app/services/employee_service.py` — `reset_password(db, employee_id, caller_role)` đổi return type từ `str` thành `tuple[str, bool]` (`temp_password`, `emailed`). Sau khi set `password_hash`/`commit` như hiện tại: nếu `email_client.is_configured()` → gọi `email_client.send_email(employee.email, "Mật khẩu tạm thời - Fuwa AMS", <nội dung có `employee.full_name` + `temp_password`>)`, `emailed` = kết quả gọi thật; chưa cấu hình → `emailed = False`, không gọi `send_email`.
- Modify: `backend/app/api/employees.py` — route `reset_password` (dòng 75-82) đổi `temp_password = await employee_service.reset_password(...)` thành `temp_password, emailed = await employee_service.reset_password(...)`, trả `{"temp_password": temp_password, "emailed": emailed}` (bỏ hardcode `False`).
- Import trong `employee_service.py` phải là `from app.core import email_client` (module reference), **không phải** `from app.core.email_client import send_email` — bài học từ bug M4 file-upload Task 1 (copy-import snapshot giá trị lúc import, `monkeypatch.setattr(email_client, "send_email", ...)` trong test sẽ vô tác dụng nếu import kiểu bare-name).

## 4. Testing

**`test_email_client.py`:**
- Chưa cấu hình (`smtp_host`/`smtp_from` rỗng) → `is_configured()` trả `False`.
- Đã cấu hình nhưng `smtplib.SMTP` raise (monkeypatch) khi gọi → `send_email` trả `False`, không raise ra ngoài.
- Đã cấu hình, `smtplib.SMTP` thành công (monkeypatch context manager) → `send_email` trả `True`; xác nhận `to`/`subject`/nội dung email (có `temp_password`) đúng.

**`test_employees.py`** (thêm vào file test reset-password đã có):
- SMTP chưa cấu hình → route trả `"emailed": false`, xác nhận `email_client.send_email` **không** được gọi (spy/monkeypatch).
- SMTP đã cấu hình, `email_client.send_email` monkeypatch trả `True` → route trả `"emailed": true`.
- SMTP đã cấu hình, `email_client.send_email` monkeypatch trả `False` (giả lập lỗi gửi) → route vẫn trả `200` với `temp_password` đúng và `"emailed": false` — reset password không bao giờ fail vì lỗi email.

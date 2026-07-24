# SMTP config + email reset mật khẩu Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gửi email thật chứa mật khẩu tạm khi HR/Director reset mật khẩu nhân viên (`POST /api/employees/{id}/reset-password`), thay vì hardcode `"emailed": false`.

**Architecture:** SMTP config đọc từ `.env` (không đổi ERD). Một module infra mới `app.core.email_client` bọc `smtplib` (stdlib), không bao giờ raise — mọi lỗi gửi email trả `False`, không ảnh hưởng luồng reset password chính. `employee_service.reset_password` gọi module này nếu đã cấu hình.

**Tech Stack:** Python stdlib `smtplib`/`email.message.EmailMessage` — không thêm dependency.

## Global Constraints

- SMTP config qua `.env`/`Settings`, không thêm cột DB nào (theo `docs/fuwa_ams_erd.sql`, không đổi ERD).
- `email_client.send_email` KHÔNG BAO GIỜ raise exception — mọi lỗi (kết nối, auth, timeout...) bắt và trả `False`. `reset_password` phải luôn trả `temp_password` thành công bất kể email có gửi được hay không — theo `docs/API_Doc_Fuwa_AMS_v1.0.md` §2.6.
- Chưa cấu hình SMTP (`smtp_host`/`smtp_from` rỗng) → `emailed = False` luôn, không thử gọi `send_email`.
- Import module-qualified: `from app.core import email_client` (không phải `from app.core.email_client import send_email`) — để test có thể `monkeypatch.setattr(email_client, "send_email", ...)` hiệu quả.

---

### Task 1: `app.core.email_client` — SMTP config + gửi email

**Files:**
- Modify: `backend/app/core/config.py`
- Modify: `backend/.env.example`
- Create: `backend/app/core/email_client.py`
- Test: `backend/tests/test_email_client.py`

**Interfaces:**
- Produces: `email_client.is_configured() -> bool`; `email_client.send_email(to: str, subject: str, body: str) -> bool` — consumed bởi Task 2's `employee_service.reset_password`.
- Consumes: `app.core.config.settings` (existing).

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_email_client.py`:

```python
import smtplib

from app.core import email_client
from app.core.config import settings


def test_is_configured_false_when_smtp_host_and_from_empty(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "smtp_from", "")

    assert email_client.is_configured() is False


def test_is_configured_true_when_smtp_host_and_from_set(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_from", "noreply@fuwa.com.vn")

    assert email_client.is_configured() is True


def test_send_email_returns_false_when_smtp_connection_raises(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_from", "noreply@fuwa.com.vn")

    def raise_connect(*args, **kwargs):
        raise OSError("Connection refused")

    monkeypatch.setattr(smtplib, "SMTP", raise_connect)

    result = email_client.send_email("target@company.com", "Subject", "Body")

    assert result is False


def test_send_email_succeeds_and_sends_correct_message(monkeypatch):
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_from", "noreply@fuwa.com.vn")
    monkeypatch.setattr(settings, "smtp_user", "user")
    monkeypatch.setattr(settings, "smtp_password", "pass")
    monkeypatch.setattr(settings, "smtp_use_tls", True)

    sent = []

    class FakeSMTP:
        def __init__(self, host, port):
            assert host == "smtp.example.com"
            assert port == 587

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            pass

        def login(self, user, password):
            assert user == "user"
            assert password == "pass"

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)

    result = email_client.send_email("target@company.com", "Mật khẩu tạm thời - Fuwa AMS", "Mật khẩu tạm: Xk9#mQ2p")

    assert result is True
    assert len(sent) == 1
    assert sent[0]["To"] == "target@company.com"
    assert sent[0]["From"] == "noreply@fuwa.com.vn"
    assert sent[0]["Subject"] == "Mật khẩu tạm thời - Fuwa AMS"
    assert sent[0].get_content().strip() == "Mật khẩu tạm: Xk9#mQ2p"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_email_client.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.core.email_client'`.

- [ ] **Step 3: Add SMTP fields to `backend/app/core/config.py`**

Modify the `Settings` class — add these 6 fields (after `frontend_origin: str = "http://localhost:5173"`):

```python
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_use_tls: bool = True
```

- [ ] **Step 4: Add SMTP example vars to `backend/.env.example`**

Append at the end of the file:

```
# Optional — reset-password emails only sent when SMTP_HOST and SMTP_FROM are both set
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=
SMTP_USE_TLS=true
```

- [ ] **Step 5: Write `backend/app/core/email_client.py`**

```python
import smtplib
from email.message import EmailMessage

from app.core.config import settings


def is_configured() -> bool:
    return bool(settings.smtp_host and settings.smtp_from)


def send_email(to: str, subject: str, body: str) -> bool:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from
    message["To"] = to
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            if settings.smtp_use_tls:
                server.starttls()
            if settings.smtp_user and settings.smtp_password:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
        return True
    except Exception:
        return False
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_email_client.py -v`
Expected: 4 passed.

- [ ] **Step 7: Run the full backend suite**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all pass, no regressions (count = previous total + 4).

- [ ] **Step 8: Commit**

```bash
git add backend/app/core/config.py backend/.env.example backend/app/core/email_client.py backend/tests/test_email_client.py
git commit -m "feat: add SMTP config + email_client (SET-04)"
```

---

### Task 2: Wire email into `POST /api/employees/{id}/reset-password`

**Files:**
- Modify: `backend/app/services/employee_service.py`
- Modify: `backend/app/api/employees.py`
- Test: `backend/tests/test_employees.py`

**Interfaces:**
- Consumes: `email_client.is_configured()`, `email_client.send_email()` (Task 1).
- Produces: `employee_service.reset_password(db, employee_id, caller_role) -> tuple[str, bool]` (was `-> str`) — return type change, no other consumers of this function exist outside `api/employees.py`.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_employees.py` (after the existing `test_reset_password_revokes_existing_refresh_tokens` test):

```python
@pytest.mark.asyncio
async def test_reset_password_not_emailed_when_smtp_not_configured(client, db_session, monkeypatch):
    from app.core import email_client

    send_calls = []

    def _fake_send_email(*args, **kwargs):
        send_calls.append((args, kwargs))
        return True

    monkeypatch.setattr(email_client, "send_email", _fake_send_email)

    token = await _login_as(client, db_session, "hr@company.com")
    emp_id = await _insert_employee(db_session, "target@company.com")
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/reset-password", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["data"]["emailed"] is False
    assert send_calls == []


@pytest.mark.asyncio
async def test_reset_password_emailed_true_when_smtp_configured_and_send_succeeds(client, db_session, monkeypatch):
    from app.core import email_client
    from app.core.config import settings

    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_from", "noreply@fuwa.com.vn")
    monkeypatch.setattr(email_client, "send_email", lambda *a, **kw: True)

    token = await _login_as(client, db_session, "hr@company.com")
    emp_id = await _insert_employee(db_session, "target@company.com")
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/reset-password", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["emailed"] is True
    assert len(body["temp_password"]) >= 10


@pytest.mark.asyncio
async def test_reset_password_still_succeeds_when_smtp_configured_but_send_fails(client, db_session, monkeypatch):
    from app.core import email_client
    from app.core.config import settings

    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_from", "noreply@fuwa.com.vn")
    monkeypatch.setattr(email_client, "send_email", lambda *a, **kw: False)

    token = await _login_as(client, db_session, "hr@company.com")
    emp_id = await _insert_employee(db_session, "target@company.com")
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/reset-password", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert body["emailed"] is False
    assert len(body["temp_password"]) >= 10
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employees.py -v -k reset_password`
Expected: the 3 new tests FAIL — `test_reset_password_not_emailed_when_smtp_not_configured` fails because `send_calls == []` doesn't hold (current code never calls `send_email` at all, so this actually passes trivially — but `test_reset_password_emailed_true_...` and `test_reset_password_still_succeeds_when_smtp_configured_but_send_fails` FAIL on `body["emailed"] is True`/matching, since the route currently hardcodes `"emailed": False` unconditionally). The pre-existing `test_reset_password_returns_temp_password` still passes unchanged.

- [ ] **Step 3: Update `backend/app/services/employee_service.py`**

Add the import — insert `from app.core import email_client` right after `from app.api.errors import AppError` (before `from app.core.security import hash_password`):

```python
from app.api.errors import AppError
from app.core import email_client
from app.core.security import hash_password
```

Replace the `reset_password` function:

```python
async def reset_password(db: AsyncSession, employee_id: str, caller_role: str) -> tuple[str, bool]:
    employee = await get_employee_or_404(db, employee_id)

    if employee.role == "DIRECTOR" and caller_role == "HR":
        raise AppError(403, "FORBIDDEN", "HR không thể reset mật khẩu tài khoản DIRECTOR")

    temp_password = _generate_temp_password()
    employee.password_hash = hash_password(temp_password)
    employee.updated_at = datetime.now(timezone.utc)
    await revoke_all_refresh_tokens(db, employee.id)
    await db.commit()

    emailed = False
    if email_client.is_configured():
        emailed = email_client.send_email(
            employee.email,
            "Mật khẩu tạm thời - Fuwa AMS",
            f"Chào {employee.full_name},\n\n"
            "Mật khẩu đăng nhập Fuwa AMS của bạn đã được đặt lại. Mật khẩu tạm thời:\n\n"
            f"{temp_password}\n\n"
            "Vui lòng đăng nhập và đổi mật khẩu ngay để đảm bảo an toàn tài khoản.",
        )
    return temp_password, emailed
```

- [ ] **Step 4: Update `backend/app/api/employees.py`**

Replace the `reset_password` route body:

```python
@router.post("/{employee_id}/reset-password")
async def reset_password(
    employee_id: str,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    temp_password, emailed = await employee_service.reset_password(db, employee_id, current["role"])
    return success_response({"temp_password": temp_password, "emailed": emailed})
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest tests/test_employees.py -v -k reset_password`
Expected: all reset_password tests pass (1 pre-existing + 3 new + the HR/DIRECTOR + revoke ones = 6 total).

- [ ] **Step 6: Run the full backend suite**

Run: `cd backend && .venv312/Scripts/python.exe -m pytest --deselect tests/test_e2e_smoke.py::test_attlog_push_processed_by_real_worker_creates_attendance_record -q`
Expected: all pass, no regressions.

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/employee_service.py backend/app/api/employees.py backend/tests/test_employees.py
git commit -m "feat: send temp-password email on reset when SMTP configured (AUTH-05)"
```

---

After both tasks: dispatch the final whole-branch review (per `superpowers:subagent-driven-development`), covering cross-task concerns such as — does `reset_password` genuinely never fail the HTTP response when `send_email` raises internally (already caught inside `email_client`, but confirm no exception can escape the service function itself)? Does `is_configured()` correctly gate every `send_email` call site (only one call site exists — confirm no other code path bypasses the check)? Then `superpowers:finishing-a-development-branch`.

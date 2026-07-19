import asyncio
import uuid

import pytest
from sqlalchemy import text

from app.core.security import hash_password


async def _insert_employee(db_session, email="hr@company.com", password="Secret@123", role="HR"):
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'Test HR', :email, :hash, :role, false, true)"
        ),
        {"id": emp_id, "email": email, "hash": hash_password(password), "role": role},
    )
    await db_session.commit()
    return emp_id


@pytest.mark.asyncio
async def test_login_success_returns_access_token_and_sets_refresh_cookie(client, db_session):
    await _insert_employee(db_session)

    response = await client.post("/api/auth/login", json={"email": "hr@company.com", "password": "Secret@123"})

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["user"]["email"] == "hr@company.com"
    assert body["data"]["user"]["role"] == "HR"
    assert body["data"]["expires_in"] == 900
    assert "fuwa_refresh" in response.cookies


@pytest.mark.asyncio
async def test_login_wrong_password_returns_401(client, db_session):
    await _insert_employee(db_session)

    response = await client.post("/api/auth/login", json={"email": "hr@company.com", "password": "WrongPass"})

    assert response.status_code == 401
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_login_unknown_email_returns_401(client, db_session):
    response = await client.post("/api/auth/login", json={"email": "nobody@company.com", "password": "x"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_login_inactive_employee_returns_401(client, db_session):
    await _insert_employee(db_session, email="gone@company.com")
    await db_session.execute(
        text("UPDATE employees SET is_active=false WHERE email='gone@company.com'")
    )
    await db_session.commit()

    response = await client.post("/api/auth/login", json={"email": "gone@company.com", "password": "Secret@123"})

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_with_valid_cookie_returns_new_access_token(client, db_session):
    await _insert_employee(db_session)
    login_resp = await client.post("/api/auth/login", json={"email": "hr@company.com", "password": "Secret@123"})
    client.cookies.update(login_resp.cookies)

    await asyncio.sleep(1.01)
    response = await client.post("/api/auth/refresh")

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["expires_in"] == 900
    assert body["data"]["access_token"] != login_resp.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_refresh_without_cookie_returns_401(client, db_session):
    response = await client.post("/api/auth/refresh")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TOKEN_EXPIRED"


@pytest.mark.asyncio
async def test_refresh_with_revoked_token_returns_401(client, db_session):
    from sqlalchemy import text

    await _insert_employee(db_session)
    login_resp = await client.post("/api/auth/login", json={"email": "hr@company.com", "password": "Secret@123"})
    client.cookies.update(login_resp.cookies)
    await db_session.execute(text("UPDATE refresh_tokens SET is_revoked=true, revoked_at=NOW()"))
    await db_session.commit()

    response = await client.post("/api/auth/refresh")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TOKEN_EXPIRED"


@pytest.mark.asyncio
async def test_logout_blacklists_token(client, db_session):
    await _insert_employee(db_session)
    login_resp = await client.post("/api/auth/login", json={"email": "hr@company.com", "password": "Secret@123"})
    token = login_resp.json()["data"]["access_token"]

    logout_resp = await client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout_resp.status_code == 200

    protected_resp = await client.get("/api/employees", headers={"Authorization": f"Bearer {token}"})
    assert protected_resp.status_code == 401
    assert protected_resp.json()["error"]["code"] == "TOKEN_REVOKED"


@pytest.mark.asyncio
async def test_logout_without_token_returns_401(client, db_session):
    response = await client.post("/api/auth/logout")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_with_expired_token_returns_401(client, db_session):
    from sqlalchemy import text

    await _insert_employee(db_session)
    login_resp = await client.post("/api/auth/login", json={"email": "hr@company.com", "password": "Secret@123"})
    client.cookies.update(login_resp.cookies)
    await db_session.execute(text("UPDATE refresh_tokens SET expires_at = NOW() - INTERVAL '1 day'"))
    await db_session.commit()

    response = await client.post("/api/auth/refresh")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TOKEN_EXPIRED"


@pytest.mark.asyncio
async def test_change_password_success(client, db_session):
    await _insert_employee(db_session)
    login_resp = await client.post("/api/auth/login", json={"email": "hr@company.com", "password": "Secret@123"})
    token = login_resp.json()["data"]["access_token"]

    response = await client.patch(
        "/api/me/password",
        json={"current_password": "Secret@123", "new_password": "NewSecret@456"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["success"] is True

    relogin = await client.post("/api/auth/login", json={"email": "hr@company.com", "password": "NewSecret@456"})
    assert relogin.status_code == 200


@pytest.mark.asyncio
async def test_change_password_wrong_current_password_returns_401(client, db_session):
    await _insert_employee(db_session)
    login_resp = await client.post("/api/auth/login", json={"email": "hr@company.com", "password": "Secret@123"})
    token = login_resp.json()["data"]["access_token"]

    response = await client.patch(
        "/api/me/password",
        json={"current_password": "WrongOldPassword", "new_password": "NewSecret@456"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_change_password_requires_auth(client, db_session):
    response = await client.patch(
        "/api/me/password", json={"current_password": "x", "new_password": "y"}
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_deactivated_employee_cannot_refresh(client, db_session):
    await _insert_employee(db_session)
    login_resp = await client.post("/api/auth/login", json={"email": "hr@company.com", "password": "Secret@123"})
    client.cookies.update(login_resp.cookies)
    await db_session.execute(text("UPDATE employees SET is_active=false WHERE email='hr@company.com'"))
    await db_session.commit()

    response = await client.post("/api/auth/refresh")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TOKEN_EXPIRED"


@pytest.mark.asyncio
async def test_change_password_revokes_existing_refresh_tokens(client, db_session):
    await _insert_employee(db_session)
    login_resp = await client.post("/api/auth/login", json={"email": "hr@company.com", "password": "Secret@123"})
    token = login_resp.json()["data"]["access_token"]
    client.cookies.update(login_resp.cookies)

    await client.patch(
        "/api/me/password",
        json={"current_password": "Secret@123", "new_password": "NewSecret@456"},
        headers={"Authorization": f"Bearer {token}"},
    )

    refresh_resp = await client.post("/api/auth/refresh")
    assert refresh_resp.status_code == 401
    assert refresh_resp.json()["error"]["code"] == "TOKEN_EXPIRED"

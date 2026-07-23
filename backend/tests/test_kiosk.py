import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text

from app.api.errors import AppError
from app.core.security import hash_password
from app.services import kiosk_service


async def _login_as(client, db_session, email, role="DIRECTOR"):
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'Test', :email, :hash, :role, false, true)"
        ),
        {"id": emp_id, "email": email, "hash": hash_password("Secret@123"), "role": role},
    )
    await db_session.commit()
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return resp.json()["data"]["access_token"], emp_id


async def _insert_office(db_session, name="Main Office"):
    office_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO offices (id, name, is_active) VALUES (:id, :name, true)"),
        {"id": office_id, "name": name},
    )
    await db_session.commit()
    return office_id


async def _insert_device(db_session, office_id=None, name="Gate Device"):
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active, office_id) "
            "VALUES (:id, :name, :sn, :tok, 4370, 0, true, :office_id)"
        ),
        {"id": device_id, "name": name, "sn": f"SN-{uuid.uuid4().hex[:8]}", "tok": uuid.uuid4().hex, "office_id": office_id},
    )
    await db_session.commit()
    return device_id


async def _insert_kiosk_token(db_session, device_id, office_id=None, created_by=None, is_active=True, token=None):
    token = token or str(uuid.uuid4())
    kiosk_id = str(uuid.uuid4())
    creator = created_by or str(uuid.uuid4())
    if created_by is None:
        await db_session.execute(
            text(
                "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
                "VALUES (:id, 'Director', :email, 'x', 'DIRECTOR', false, true)"
            ),
            {"id": creator, "email": f"{uuid.uuid4().hex[:8]}@company.com"},
        )
    await db_session.execute(
        text(
            "INSERT INTO kiosk_tokens (id, token, device_id, office_id, created_by, is_active) "
            "VALUES (:id, :token, :device_id, :office_id, :created_by, :active)"
        ),
        {"id": kiosk_id, "token": token, "device_id": device_id, "office_id": office_id, "created_by": creator, "active": is_active},
    )
    await db_session.commit()
    return kiosk_id, token


@pytest.mark.asyncio
async def test_create_kiosk_token_auto_derives_office_id(db_session):
    office_id = await _insert_office(db_session)
    device_id = await _insert_device(db_session, office_id=office_id)
    creator_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, allow_remote, is_active) "
            "VALUES (:id, 'Director', :email, 'x', 'DIRECTOR', false, true)"
        ),
        {"id": creator_id, "email": f"{uuid.uuid4().hex[:8]}@company.com"},
    )
    await db_session.commit()

    result = await kiosk_service.create_kiosk_token(db_session, device_id, None, creator_id)
    assert "kiosk_token" in result
    assert "setup_url" in result

    row = (await db_session.execute(
        text("SELECT office_id FROM kiosk_tokens WHERE token = :t"), {"t": result["kiosk_token"]}
    )).fetchone()
    assert str(row.office_id) == office_id


@pytest.mark.asyncio
async def test_validate_and_touch_kiosk_token_updates_last_used_at(db_session):
    device_id = await _insert_device(db_session)
    kiosk_id, token = await _insert_kiosk_token(db_session, device_id)

    kiosk = await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    assert str(kiosk.id) == kiosk_id
    assert kiosk.last_used_at is not None


@pytest.mark.asyncio
async def test_validate_and_touch_kiosk_token_rejects_inactive(db_session):
    device_id = await _insert_device(db_session)
    _, token = await _insert_kiosk_token(db_session, device_id, is_active=False)

    with pytest.raises(AppError) as exc:
        await kiosk_service.validate_and_touch_kiosk_token(db_session, token)
    assert exc.value.code == "INVALID_KIOSK_TOKEN"


@pytest.mark.asyncio
async def test_validate_and_touch_kiosk_token_rejects_unknown_token(db_session):
    with pytest.raises(AppError) as exc:
        await kiosk_service.validate_and_touch_kiosk_token(db_session, "not-a-real-token")
    assert exc.value.code == "INVALID_KIOSK_TOKEN"


@pytest.mark.asyncio
async def test_kiosk_token_route_requires_director_role(client, db_session):
    token, _ = await _login_as(client, db_session, "hr-kiosk1@company.com", role="HR")
    device_id = await _insert_device(db_session)
    resp = await client.post(
        "/api/auth/kiosk-token", json={"device_id": device_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_kiosk_token_route_creates_token_for_director(client, db_session):
    token, _ = await _login_as(client, db_session, "director-kiosk1@company.com")
    device_id = await _insert_device(db_session)
    resp = await client.post(
        "/api/auth/kiosk-token", json={"device_id": device_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert "kiosk_token" in resp.json()["data"]


@pytest.mark.asyncio
async def test_kiosk_session_route_sets_cookie(client, db_session):
    device_id = await _insert_device(db_session)
    _, raw_token = await _insert_kiosk_token(db_session, device_id)

    resp = await client.get(f"/api/kiosk/session?t={raw_token}")
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    assert "fuwa_kiosk_token" in resp.cookies


@pytest.mark.asyncio
async def test_kiosk_session_route_rejects_invalid_token(client, db_session):
    resp = await client.get("/api/kiosk/session?t=bogus")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "INVALID_KIOSK_TOKEN"

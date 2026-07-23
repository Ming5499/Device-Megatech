import uuid
from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import text

from app.core.security import hash_password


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


async def _insert_company(db_session, name="Test Co"):
    company_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO companies (id, name, address, timezone, gps_radius_meters, default_work_days, "
            "default_start_time, default_end_time, default_tolerance_min) "
            "VALUES (:id, :name, 'Da Nang', 'Asia/Ho_Chi_Minh', 100, '{1,2,3,4,5}', '08:30', '17:30', 10)"
        ),
        {"id": company_id, "name": name},
    )
    await db_session.commit()
    return company_id


def _make_test_image_bytes(fmt="PNG", size=(600, 600)):
    img = Image.new("RGBA" if fmt == "PNG" else "RGB", size, (10, 20, 30, 255) if fmt == "PNG" else (10, 20, 30))
    buf = BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_get_settings_returns_company_info(client, db_session):
    await _insert_company(db_session, name="Fuwa Test Co")
    token, _ = await _login_as(client, db_session, "director-settings1@company.com")

    resp = await client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["company_name"] == "Fuwa Test Co"
    assert data["default_start_time"] == "08:30"
    assert data["default_work_days"] == [1, 2, 3, 4, 5]


@pytest.mark.asyncio
async def test_get_settings_allows_hr(client, db_session):
    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "hr-settings1@company.com", role="HR")

    resp = await client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_patch_settings_updates_only_sent_fields(client, db_session):
    await _insert_company(db_session, name="Original Name")
    token, _ = await _login_as(client, db_session, "director-settings2@company.com")

    resp = await client.patch(
        "/api/settings", json={"gps_radius_meters": 250},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200

    get_resp = await client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    data = get_resp.json()["data"]
    assert data["gps_radius_meters"] == 250
    assert data["company_name"] == "Original Name"  # untouched


@pytest.mark.asyncio
async def test_patch_settings_maps_company_name_to_name_column(client, db_session):
    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "director-settings3@company.com")

    resp = await client.patch(
        "/api/settings", json={"company_name": "Renamed Co"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200

    row = (await db_session.execute(text("SELECT name FROM companies LIMIT 1"))).fetchone()
    assert row.name == "Renamed Co"


@pytest.mark.asyncio
async def test_patch_settings_requires_director(client, db_session):
    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "hr-settings2@company.com", role="HR")

    resp = await client.patch(
        "/api/settings", json={"gps_radius_meters": 250},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_upload_logo_sets_logo_url(client, db_session, tmp_path, monkeypatch):
    from app.services import upload_service
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))

    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "director-settings4@company.com")

    resp = await client.post(
        "/api/settings/logo",
        files={"logo": ("logo.png", _make_test_image_bytes(), "image/png")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["logo_url"] == "/uploads/logo.png"

    get_resp = await client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    assert get_resp.json()["data"]["logo_url"] == "/uploads/logo.png"


@pytest.mark.asyncio
async def test_upload_logo_requires_director(client, db_session, tmp_path, monkeypatch):
    from app.services import upload_service
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))

    await _insert_company(db_session)
    token, _ = await _login_as(client, db_session, "hr-settings3@company.com", role="HR")

    resp = await client.post(
        "/api/settings/logo",
        files={"logo": ("logo.png", _make_test_image_bytes(), "image/png")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_patch_settings_ignores_explicit_null_fields(client, db_session):
    await _insert_company(db_session, name="Keep Me")
    token, _ = await _login_as(client, db_session, "director-settings5@company.com")

    resp = await client.patch(
        "/api/settings", json={"company_name": None, "gps_radius_meters": 300},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200

    get_resp = await client.get("/api/settings", headers={"Authorization": f"Bearer {token}"})
    data = get_resp.json()["data"]
    assert data["company_name"] == "Keep Me"
    assert data["gps_radius_meters"] == 300

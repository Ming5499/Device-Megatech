import uuid
from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import text

from app.core.security import hash_password


async def _insert_department(db_session, name="IT"):
    dept_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO departments (id, name) VALUES (:id, :name)"), {"id": dept_id, "name": name}
    )
    return dept_id


async def _insert_employee(db_session, email, role="EMPLOYEE", full_name="Test User", department_id=None, is_active=True):
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, department_id, allow_remote, is_active) "
            "VALUES (:id, :full_name, :email, :hash, :role, :dept_id, false, :is_active)"
        ),
        {
            "id": emp_id,
            "full_name": full_name,
            "email": email,
            "hash": hash_password("Secret@123"),
            "role": role,
            "dept_id": department_id,
            "is_active": is_active,
        },
    )
    return emp_id


async def _login_as(client, db_session, email, role="HR"):
    await _insert_employee(db_session, email, role=role)
    await db_session.commit()
    resp = await client.post("/api/auth/login", json={"email": email, "password": "Secret@123"})
    return resp.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_list_employees_returns_paginated_results(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    await _insert_employee(db_session, "a@company.com")
    await _insert_employee(db_session, "b@company.com")
    await db_session.commit()

    response = await client.get("/api/employees", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["meta"]["total"] == 3  # hr@company.com + a + b
    assert len(body["data"]) == 3


@pytest.mark.asyncio
async def test_list_employees_filter_by_department(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    dept_id = await _insert_department(db_session, "Sales")
    await _insert_employee(db_session, "sales1@company.com", department_id=dept_id)
    await _insert_employee(db_session, "other@company.com")
    await db_session.commit()

    response = await client.get(
        "/api/employees", params={"dept_id": dept_id}, headers={"Authorization": f"Bearer {token}"}
    )

    body = response.json()
    assert body["meta"]["total"] == 1
    assert body["data"][0]["email"] == "sales1@company.com"
    assert body["data"][0]["department"]["name"] == "Sales"


@pytest.mark.asyncio
async def test_list_employees_default_excludes_inactive(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    await _insert_employee(db_session, "leaver@company.com", is_active=False)
    await db_session.commit()

    response = await client.get("/api/employees", headers={"Authorization": f"Bearer {token}"})

    emails = [e["email"] for e in response.json()["data"]]
    assert "leaver@company.com" not in emails


@pytest.mark.asyncio
async def test_list_employees_employee_role_forbidden(client, db_session):
    token = await _login_as(client, db_session, "emp@company.com", role="EMPLOYEE")

    response = await client.get("/api/employees", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_create_employee_success(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    await db_session.commit()

    response = await client.post(
        "/api/employees",
        json={
            "full_name": "Lê Minh Cường",
            "email": "cuong@company.com",
            "password": "TempPass@123",
            "role": "EMPLOYEE",
            "allow_remote": False,
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["email"] == "cuong@company.com"
    assert body["data"]["full_name"] == "Lê Minh Cường"


@pytest.mark.asyncio
async def test_create_employee_duplicate_email_returns_409(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    await db_session.commit()
    payload = {
        "full_name": "Dup",
        "email": "hr@company.com",
        "password": "x",
        "role": "EMPLOYEE",
    }

    response = await client.post("/api/employees", json=payload, headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EMAIL_EXISTS"


@pytest.mark.asyncio
async def test_create_employee_duplicate_device_user_id_returns_409(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    await _insert_employee(db_session, "existing@company.com")
    await db_session.execute(
        text("UPDATE employees SET device_user_id='12345' WHERE email='existing@company.com'")
    )
    await db_session.commit()

    response = await client.post(
        "/api/employees",
        json={
            "full_name": "New",
            "email": "new@company.com",
            "password": "x",
            "role": "EMPLOYEE",
            "device_user_id": "12345",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DEVICE_USER_ID_EXISTS"


@pytest.mark.asyncio
async def test_hr_cannot_create_director_returns_403(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com", role="HR")
    await db_session.commit()

    response = await client.post(
        "/api/employees",
        json={
            "full_name": "Tự phong",
            "email": "selfpromote@company.com",
            "password": "x",
            "role": "DIRECTOR",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_director_can_create_director(client, db_session):
    token = await _login_as(client, db_session, "boss@company.com", role="DIRECTOR")
    await db_session.commit()

    response = await client.post(
        "/api/employees",
        json={
            "full_name": "New Director",
            "email": "newdirector@company.com",
            "password": "x",
            "role": "DIRECTOR",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["role"] == "DIRECTOR"


@pytest.mark.asyncio
async def test_create_employee_invalid_role_returns_422(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    await db_session.commit()

    response = await client.post(
        "/api/employees",
        json={
            "full_name": "Bad Role",
            "email": "badrole@company.com",
            "password": "x",
            "role": "SUPERADMIN",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_employee_invalid_email_returns_422(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    await db_session.commit()

    response = await client.post(
        "/api/employees",
        json={
            "full_name": "Bad Email",
            "email": "not-an-email",
            "password": "x",
            "role": "EMPLOYEE",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_employee_detail_success(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    emp_id = await _insert_employee(db_session, "target@company.com", full_name="Target Person")
    await db_session.commit()

    response = await client.get(f"/api/employees/{emp_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["data"]["full_name"] == "Target Person"


@pytest.mark.asyncio
async def test_get_employee_detail_not_found_returns_404(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    await db_session.commit()

    response = await client.get(f"/api/employees/{uuid.uuid4()}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.asyncio
async def test_update_employee_success(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    emp_id = await _insert_employee(db_session, "target@company.com")
    await db_session.commit()

    response = await client.patch(
        f"/api/employees/{emp_id}",
        json={"allow_remote": True},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["allow_remote"] is True


@pytest.mark.asyncio
async def test_update_employee_sets_attention_note_and_leaves_it_unacknowledged(client, db_session):
    token = await _login_as(client, db_session, "hr-note1@company.com")
    emp_id = await _insert_employee(db_session, "target-note1@company.com")
    await db_session.commit()

    response = await client.patch(
        f"/api/employees/{emp_id}",
        json={"attention_note": "Nhắc gặp HR gấp"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["attention_note"] == "Nhắc gặp HR gấp"
    assert data["attention_note_acknowledged_at"] is None


@pytest.mark.asyncio
async def test_update_employee_reacknowledging_same_note_value_does_not_reset_acknowledged_at(client, db_session):
    token = await _login_as(client, db_session, "hr-note2@company.com")
    emp_id = await _insert_employee(db_session, "target-note2@company.com")
    await db_session.commit()

    await client.patch(
        f"/api/employees/{emp_id}",
        json={"attention_note": "Nhắc gặp HR gấp"},
        headers={"Authorization": f"Bearer {token}"},
    )
    await db_session.execute(
        text("UPDATE employees SET attention_note_acknowledged_at = NOW() WHERE id = :id"),
        {"id": emp_id},
    )
    await db_session.commit()

    response = await client.patch(
        f"/api/employees/{emp_id}",
        json={"attention_note": "Nhắc gặp HR gấp"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["data"]["attention_note_acknowledged_at"] is not None


@pytest.mark.asyncio
async def test_update_employee_changing_note_value_resets_acknowledged_at(client, db_session):
    token = await _login_as(client, db_session, "hr-note3@company.com")
    emp_id = await _insert_employee(db_session, "target-note3@company.com")
    await db_session.commit()

    await client.patch(
        f"/api/employees/{emp_id}",
        json={"attention_note": "Nhắc gặp HR gấp"},
        headers={"Authorization": f"Bearer {token}"},
    )
    await db_session.execute(
        text("UPDATE employees SET attention_note_acknowledged_at = NOW() WHERE id = :id"),
        {"id": emp_id},
    )
    await db_session.commit()

    response = await client.patch(
        f"/api/employees/{emp_id}",
        json={"attention_note": "Thiếu giấy tờ, nộp lại"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["attention_note"] == "Thiếu giấy tờ, nộp lại"
    assert data["attention_note_acknowledged_at"] is None


@pytest.mark.asyncio
async def test_enroll_biometric_fires_background_task_and_returns_immediately(client, db_session, monkeypatch):
    calls = []

    def fake_trigger_enrollment(ip, port, comm_key, device_user_id, biometric_type):
        calls.append((ip, port, comm_key, device_user_id, biometric_type))
        from app.services.zk_tcp_client import EnrollResult
        return EnrollResult(ok=True)

    monkeypatch.setattr("app.services.device_service.zk_tcp_client.trigger_enrollment", fake_trigger_enrollment)

    token = await _login_as(client, db_session, "hr-enroll1@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll1@company.com")
    await db_session.execute(text("UPDATE employees SET device_user_id = '1001' WHERE id = :id"), {"id": emp_id})
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, ip_address, port, comm_key, "
             "last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'ENRDEV001', 'tok', '192.168.1.50', 4370, 123456, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": device_id, "biometric_type": "fingerprint"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert "message" in response.json()["data"]
    # httpx's ASGITransport awaits the whole ASGI cycle including BackgroundTasks, so by
    # the time this await returns, the (fake, instant) background call has already run --
    # this assertion is deterministic in tests even though production requests return to
    # the real browser before the background task finishes.
    assert calls == [("192.168.1.50", 4370, 123456, "1001", "fingerprint")]


@pytest.mark.asyncio
async def test_enroll_biometric_rejects_face_before_queuing_background_task(client, db_session, monkeypatch):
    calls = []

    def fake_trigger_enrollment(*args, **kwargs):
        calls.append(args)
        from app.services.zk_tcp_client import EnrollResult
        return EnrollResult(ok=True)

    monkeypatch.setattr("app.services.device_service.zk_tcp_client.trigger_enrollment", fake_trigger_enrollment)

    token = await _login_as(client, db_session, "hr-enroll2@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll2@company.com")
    await db_session.execute(text("UPDATE employees SET device_user_id = '1002' WHERE id = :id"), {"id": emp_id})
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, ip_address, port, comm_key, "
             "last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'ENRDEV002', 'tok', '192.168.1.51', 4370, 0, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": device_id, "biometric_type": "face"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "BIOMETRIC_TYPE_NOT_SUPPORTED"
    assert calls == []  # never reached the background task -- rejected synchronously first


@pytest.mark.asyncio
async def test_remove_from_device_success(client, db_session, monkeypatch):
    calls = []

    def fake_delete_user(ip, port, comm_key, device_user_id, zk_factory=None):
        calls.append((ip, port, comm_key, device_user_id))
        from app.services.zk_tcp_client import EnrollResult
        return EnrollResult(ok=True)

    monkeypatch.setattr("app.services.device_service.zk_tcp_client.delete_user", fake_delete_user)

    token = await _login_as(client, db_session, "hr-remove1@company.com")
    emp_id = await _insert_employee(db_session, "target-remove1@company.com")
    await db_session.execute(text("UPDATE employees SET device_user_id = '2001' WHERE id = :id"), {"id": emp_id})
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, ip_address, port, comm_key, "
             "last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'RMDEV001', 'tok', '192.168.1.60', 4370, 0, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/remove-from-device",
        json={"device_id": device_id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert calls == [("192.168.1.60", 4370, 0, "2001")]


@pytest.mark.asyncio
async def test_remove_from_device_rejects_employee_without_device_user_id(client, db_session):
    token = await _login_as(client, db_session, "hr-remove2@company.com")
    emp_id = await _insert_employee(db_session, "target-remove2@company.com")
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, port, comm_key, "
             "last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'RMDEV002', 'tok', 4370, 0, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/remove-from-device",
        json={"device_id": device_id},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "NO_DEVICE_USER_ID"


@pytest.mark.asyncio
async def test_enroll_biometric_rejects_employee_without_device_user_id(client, db_session):
    token = await _login_as(client, db_session, "hr-enroll3@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll3@company.com")
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'ENRDEV003', 'tok', 4370, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": device_id, "biometric_type": "fingerprint"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "NO_DEVICE_USER_ID"


@pytest.mark.asyncio
async def test_enroll_biometric_rejects_unknown_device(client, db_session):
    token = await _login_as(client, db_session, "hr-enroll4@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll4@company.com")
    await db_session.execute(text("UPDATE employees SET device_user_id = '1004' WHERE id = :id"), {"id": emp_id})
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": str(uuid.uuid4()), "biometric_type": "fingerprint"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_enroll_biometric_unknown_device_wins_over_missing_device_user_id(client, db_session):
    # Employee has NO device_user_id AND the device_id doesn't exist -- device-not-found
    # must win (404), proving get_device_or_404 runs before the PIN check inside
    # start_biometric_enrollment, not the other way around.
    token = await _login_as(client, db_session, "hr-enroll6@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll6@company.com")
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": str(uuid.uuid4()), "biometric_type": "fingerprint"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_enroll_biometric_employee_role_forbidden(client, db_session):
    token = await _login_as(client, db_session, "emp-enroll7@company.com", role="EMPLOYEE")
    emp_id = await _insert_employee(db_session, "target-enroll7@company.com")
    await db_session.execute(text("UPDATE employees SET device_user_id = '1007' WHERE id = :id"), {"id": emp_id})
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text("INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
             "VALUES (:id, 'Test Device', 'ENRDEV007', 'tok', 4370, 0, true)"),
        {"id": device_id},
    )
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/enroll-biometric",
        json={"device_id": device_id, "biometric_type": "fingerprint"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_get_employee_includes_biometric_enrollment_fields(client, db_session):
    token = await _login_as(client, db_session, "hr-enroll5@company.com")
    emp_id = await _insert_employee(db_session, "target-enroll5@company.com")
    await db_session.commit()

    response = await client.get(f"/api/employees/{emp_id}", headers={"Authorization": f"Bearer {token}"})

    data = response.json()["data"]
    assert data["fingerprint_enrolled_at"] is None
    assert data["face_enrolled_at"] is None


@pytest.mark.asyncio
async def test_hr_cannot_update_director_returns_403(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    director_id = await _insert_employee(db_session, "boss@company.com", role="DIRECTOR")
    await db_session.commit()

    response = await client.patch(
        f"/api/employees/{director_id}",
        json={"job_title": "New Title"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_delete_employee_success(client, db_session):
    token = await _login_as(client, db_session, "director@company.com", role="DIRECTOR")
    emp_id = await _insert_employee(db_session, "gone@company.com")
    await db_session.commit()

    response = await client.delete(f"/api/employees/{emp_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    check = await client.get(
        "/api/employees", params={"is_active": False}, headers={"Authorization": f"Bearer {token}"}
    )
    emails = [e["email"] for e in check.json()["data"]]
    assert "gone@company.com" in emails


@pytest.mark.asyncio
async def test_hr_cannot_delete_employee_returns_403(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com", role="HR")
    emp_id = await _insert_employee(db_session, "target@company.com")
    await db_session.commit()

    response = await client.delete(f"/api/employees/{emp_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_director_cannot_delete_self_returns_400(client, db_session):
    await _insert_employee(db_session, "director@company.com", role="DIRECTOR")
    await db_session.commit()
    login_resp = await client.post(
        "/api/auth/login", json={"email": "director@company.com", "password": "Secret@123"}
    )
    token = login_resp.json()["data"]["access_token"]
    self_id = login_resp.json()["data"]["user"]["id"]

    response = await client.delete(f"/api/employees/{self_id}", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "CANNOT_DELETE_SELF"


@pytest.mark.asyncio
async def test_reset_password_returns_temp_password(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    emp_id = await _insert_employee(db_session, "target@company.com")
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{emp_id}/reset-password", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert len(body["temp_password"]) >= 10
    assert body["emailed"] is False

    relogin = await client.post(
        "/api/auth/login", json={"email": "target@company.com", "password": body["temp_password"]}
    )
    assert relogin.status_code == 200


@pytest.mark.asyncio
async def test_hr_cannot_reset_director_password_returns_403(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com", role="HR")
    director_id = await _insert_employee(db_session, "boss@company.com", role="DIRECTOR")
    await db_session.commit()

    response = await client.post(
        f"/api/employees/{director_id}/reset-password", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.asyncio
async def test_reset_password_revokes_existing_refresh_tokens(client, db_session):
    token = await _login_as(client, db_session, "hr@company.com")
    emp_id = await _insert_employee(db_session, "target@company.com")
    await db_session.commit()

    login_resp = await client.post("/api/auth/login", json={"email": "target@company.com", "password": "Secret@123"})
    client.cookies.update(login_resp.cookies)

    await client.post(f"/api/employees/{emp_id}/reset-password", headers={"Authorization": f"Bearer {token}"})

    refresh_resp = await client.post("/api/auth/refresh")
    assert refresh_resp.status_code == 401
    assert refresh_resp.json()["error"]["code"] == "TOKEN_EXPIRED"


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


def _make_test_image_bytes():
    img = Image.new("RGB", (600, 600), (10, 20, 30))
    buf = BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_upload_employee_photo_sets_photo_url(client, db_session, tmp_path, monkeypatch):
    from app.services import upload_service
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))

    token = await _login_as(client, db_session, "director-photo1@company.com", role="DIRECTOR")
    emp_id = await _insert_employee(db_session, "photo-emp1@company.com")
    await db_session.commit()

    resp = await client.post(
        f"/api/employees/{emp_id}/photo",
        files={"photo": ("test.jpg", _make_test_image_bytes(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["photo_url"].startswith("/uploads/photos/")

    get_resp = await client.get(f"/api/employees/{emp_id}", headers={"Authorization": f"Bearer {token}"})
    assert get_resp.json()["data"]["photo_url"] == resp.json()["data"]["photo_url"]


@pytest.mark.asyncio
async def test_upload_employee_photo_rejects_oversized_file(client, db_session, tmp_path, monkeypatch):
    from app.services import upload_service
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))

    token = await _login_as(client, db_session, "director-photo2@company.com", role="DIRECTOR")
    emp_id = await _insert_employee(db_session, "photo-emp2@company.com")
    await db_session.commit()

    resp = await client.post(
        f"/api/employees/{emp_id}/photo",
        files={"photo": ("big.jpg", b"x" * (2 * 1024 * 1024 + 1), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "INVALID_FILE"


@pytest.mark.asyncio
async def test_upload_employee_photo_requires_director_or_hr(client, db_session, tmp_path, monkeypatch):
    from app.services import upload_service
    monkeypatch.setattr(upload_service, "UPLOADS_ROOT", str(tmp_path))

    token = await _login_as(client, db_session, "employee-photo1@company.com", role="EMPLOYEE")
    emp_id = await _insert_employee(db_session, "photo-emp3@company.com")
    await db_session.commit()

    resp = await client.post(
        f"/api/employees/{emp_id}/photo",
        files={"photo": ("test.jpg", _make_test_image_bytes(), "image/jpeg")},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403

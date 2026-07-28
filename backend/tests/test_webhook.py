import uuid

import pytest
from sqlalchemy import text


async def _insert_device(db_session, serial="ABC12345", token="devtoken123"):
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
            "VALUES (:id, 'Test Device', :serial, :token, 4370, 0, true)"
        ),
        {"id": device_id, "serial": serial, "token": token},
    )
    await db_session.commit()
    return device_id


async def _insert_employee(db_session, device_user_id, email="enrolltest@company.com"):
    emp_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role, device_user_id, allow_remote, is_active) "
            "VALUES (:id, 'Enroll Test', :email, 'x', 'EMPLOYEE', :duid, false, true)"
        ),
        {"id": emp_id, "email": email, "duid": device_user_id},
    )
    await db_session.commit()
    return emp_id


@pytest.mark.asyncio
async def test_handshake_known_device_returns_config(client, db_session):
    await _insert_device(db_session, serial="ABC12345")

    response = await client.get("/iclock/cdata", params={"SN": "ABC12345", "options": "all", "pushver": "2.2"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    body = response.text
    assert "GET OPTION FROM: ABC12345" in body
    assert "ATTLOGStamp=0" in body
    assert "Realtime=1" in body


@pytest.mark.asyncio
async def test_handshake_updates_last_online_at(client, db_session):
    device_id = await _insert_device(db_session, serial="ONLINE001")

    await client.get("/iclock/cdata", params={"SN": "ONLINE001"})

    result = await db_session.execute(text("SELECT last_online_at FROM devices WHERE id = :id"), {"id": device_id})
    assert result.scalar_one() is not None


@pytest.mark.asyncio
async def test_handshake_unknown_serial_returns_401(client, db_session):
    response = await client.get("/iclock/cdata", params={"SN": "NOTREGISTERED"})

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_attlog_push_creates_device_events(client, db_session):
    device_id = await _insert_device(db_session, serial="ATTLOG001")

    body = "ATTLOG\n12345\t2026-07-20 08:22:05\t0\t15\t0\t0\n12346\t2026-07-20 08:23:11\t0\t1\t0\t0\n"
    response = await client.post(
        "/iclock/cdata", params={"SN": "ATTLOG001", "table": "ATTLOG", "Stamp": 0}, content=body.encode()
    )

    assert response.status_code == 200
    assert response.text.strip() == "OK: 2"

    result = await db_session.execute(text("SELECT COUNT(*) FROM device_events WHERE device_id = :id"), {"id": device_id})
    assert result.scalar_one() == 2


@pytest.mark.asyncio
async def test_attlog_push_maps_status_and_verify_correctly(client, db_session):
    await _insert_device(db_session, serial="ATTLOG002")

    body = "ATTLOG\n55001\t2026-07-20 08:22:05\t0\t15\t0\t0\n55001\t2026-07-20 17:30:00\t1\t1\t0\t0\n"
    await client.post("/iclock/cdata", params={"SN": "ATTLOG002"}, content=body.encode())

    result = await db_session.execute(
        text("SELECT event_type, verify_mode FROM device_events WHERE device_user_id = '55001' ORDER BY event_time")
    )
    rows = result.fetchall()
    assert rows[0].event_type == "checkin"
    assert rows[0].verify_mode == "face"
    assert rows[1].event_type == "checkout"
    assert rows[1].verify_mode == "fingerprint"


@pytest.mark.asyncio
async def test_attlog_push_unknown_device_returns_error(client, db_session):
    response = await client.post("/iclock/cdata", params={"SN": "NOTREGISTERED"}, content=b"ATTLOG\n")

    assert response.text.strip() == "ERROR"


@pytest.mark.asyncio
async def test_fp_push_sets_fingerprint_enrolled_at(client, db_session):
    await _insert_device(db_session, serial="FPDEV001")
    emp_id = await _insert_employee(db_session, "2001")

    response = await client.post(
        "/iclock/cdata", params={"SN": "FPDEV001", "table": "FP"}, content=b"2001\t6\t498\t1\tSOMETEMPLATEDATA\n"
    )

    assert response.status_code == 200
    result = await db_session.execute(
        text("SELECT fingerprint_enrolled_at, face_enrolled_at FROM employees WHERE id = :id"), {"id": emp_id}
    )
    row = result.one()
    assert row.fingerprint_enrolled_at is not None
    assert row.face_enrolled_at is None


@pytest.mark.asyncio
async def test_face_push_sets_face_enrolled_at(client, db_session):
    await _insert_device(db_session, serial="FACEDEV001")
    emp_id = await _insert_employee(db_session, "2002")

    response = await client.post(
        "/iclock/cdata", params={"SN": "FACEDEV001", "table": "FACE"}, content=b"2002\t50\t1024\tSOMEFACEDATA\n"
    )

    assert response.status_code == 200
    result = await db_session.execute(
        text("SELECT fingerprint_enrolled_at, face_enrolled_at FROM employees WHERE id = :id"), {"id": emp_id}
    )
    row = result.one()
    assert row.fingerprint_enrolled_at is None
    assert row.face_enrolled_at is not None


@pytest.mark.asyncio
async def test_biodata_push_sets_fingerprint_enrolled_at_when_valid(client, db_session):
    # Exact format captured from a real SenseFace 4A (2026-07-29, see docs/decisions.md) --
    # PIN lives in a "Pin=" field, not the bare first tab-separated token like FP/FACE.
    await _insert_device(db_session, serial="BIODEV001")
    emp_id = await _insert_employee(db_session, "007")

    body = (
        b"BIODATA Pin=007\tNo=0\tIndex=0\tValid=1\tDuress=0\tType=1\t"
        b"MajorVer=13\tMinorVer=0\tFormat=0\tTmp=apUBEBgEWCsBAA0AAX6eAAgJCgu3cis\n"
    )
    response = await client.post("/iclock/cdata", params={"SN": "BIODEV001", "table": "BIODATA"}, content=body)

    assert response.status_code == 200
    assert response.text.strip() == "OK: 1"
    result = await db_session.execute(
        text("SELECT fingerprint_enrolled_at, face_enrolled_at FROM employees WHERE id = :id"), {"id": emp_id}
    )
    row = result.one()
    assert row.fingerprint_enrolled_at is not None
    assert row.face_enrolled_at is None


@pytest.mark.asyncio
async def test_biodata_push_ignores_invalid_template(client, db_session):
    await _insert_device(db_session, serial="BIODEV002")
    emp_id = await _insert_employee(db_session, "008")

    body = b"BIODATA Pin=008\tNo=0\tIndex=0\tValid=0\tDuress=0\tType=1\tMajorVer=13\tMinorVer=0\tFormat=0\tTmp=X\n"
    response = await client.post("/iclock/cdata", params={"SN": "BIODEV002", "table": "BIODATA"}, content=body)

    assert response.text.strip() == "OK: 0"
    result = await db_session.execute(
        text("SELECT fingerprint_enrolled_at FROM employees WHERE id = :id"), {"id": emp_id}
    )
    assert result.one().fingerprint_enrolled_at is None


@pytest.mark.asyncio
async def test_biodata_push_ignores_unconfirmed_biometric_type(client, db_session):
    # Type=1 is the only value confirmed against real hardware (fingerprint) --
    # any other Type is skipped rather than guessed to map to face_enrolled_at.
    await _insert_device(db_session, serial="BIODEV003")
    emp_id = await _insert_employee(db_session, "009")

    body = b"BIODATA Pin=009\tNo=0\tIndex=0\tValid=1\tDuress=0\tType=2\tMajorVer=13\tMinorVer=0\tFormat=0\tTmp=X\n"
    response = await client.post("/iclock/cdata", params={"SN": "BIODEV003", "table": "BIODATA"}, content=body)

    assert response.text.strip() == "OK: 0"
    result = await db_session.execute(
        text("SELECT fingerprint_enrolled_at, face_enrolled_at FROM employees WHERE id = :id"), {"id": emp_id}
    )
    row = result.one()
    assert row.fingerprint_enrolled_at is None
    assert row.face_enrolled_at is None


@pytest.mark.asyncio
async def test_fp_push_ignores_unknown_pin(client, db_session):
    await _insert_device(db_session, serial="FPDEV002")

    response = await client.post(
        "/iclock/cdata", params={"SN": "FPDEV002", "table": "FP"}, content=b"9999\t6\t498\t1\tDATA\n"
    )

    assert response.status_code == 200
    assert response.text.strip() == "OK: 0"


@pytest.mark.asyncio
async def test_fp_push_handles_multiple_lines(client, db_session):
    await _insert_device(db_session, serial="FPDEV003")
    emp1_id = await _insert_employee(db_session, "3001", email="multi1@company.com")
    emp2_id = await _insert_employee(db_session, "3002", email="multi2@company.com")

    response = await client.post(
        "/iclock/cdata", params={"SN": "FPDEV003", "table": "FP"},
        content=b"3001\t6\t498\t1\tDATA1\n3002\t6\t498\t1\tDATA2\n",
    )

    assert response.text.strip() == "OK: 2"
    result = await db_session.execute(
        text("SELECT id FROM employees WHERE fingerprint_enrolled_at IS NOT NULL AND id IN (:e1, :e2)"),
        {"e1": emp1_id, "e2": emp2_id},
    )
    assert {row.id for row in result.all()} == {uuid.UUID(emp1_id), uuid.UUID(emp2_id)}


@pytest.mark.asyncio
async def test_handshake_transflag_includes_enrollment_flags(client, db_session):
    await _insert_device(db_session, serial="TFDEV001")

    response = await client.get("/iclock/cdata", params={"SN": "TFDEV001"})

    assert "TransFlag=TransData AttLog EnrollFP FACE" in response.text


@pytest.mark.asyncio
async def test_getrequest_no_pending_command_returns_ok(client, db_session):
    await _insert_device(db_session, serial="HB-001")

    response = await client.get("/iclock/getrequest", params={"SN": "HB-001"})

    assert response.status_code == 200
    assert response.text.strip() == "OK"


@pytest.mark.asyncio
async def test_getrequest_returns_oldest_pending_command_and_marks_sent(client, db_session):
    device_id = await _insert_device(db_session, serial="HB-002")
    await db_session.execute(
        text(
            "INSERT INTO device_commands (device_id, command_text, status, created_at) "
            "VALUES (:did, 'DATE TIME:2026-07-20 08:00:00', 'pending', NOW() - INTERVAL '1 minute')"
        ),
        {"did": device_id},
    )
    await db_session.execute(
        text("INSERT INTO device_commands (device_id, command_text, status, created_at) VALUES (:did, 'REBOOT', 'pending', NOW())"),
        {"did": device_id},
    )
    await db_session.commit()

    response = await client.get("/iclock/getrequest", params={"SN": "HB-002"})

    assert response.status_code == 200
    body = response.text.strip()
    assert body.startswith("C:")
    assert "DATE TIME:2026-07-20 08:00:00" in body

    result = await db_session.execute(
        text("SELECT status FROM device_commands WHERE command_text = 'DATE TIME:2026-07-20 08:00:00'")
    )
    assert result.scalar_one() == "sent"


@pytest.mark.asyncio
async def test_getrequest_unknown_device_returns_ok_not_error(client, db_session):
    response = await client.get("/iclock/getrequest", params={"SN": "NOTREGISTERED"})

    assert response.status_code == 200
    assert response.text.strip() == "OK"


@pytest.mark.asyncio
async def test_devicecmd_success_marks_command_done(client, db_session):
    device_id = await _insert_device(db_session, serial="CMD-001")
    result = await db_session.execute(
        text(
            "INSERT INTO device_commands (device_id, command_text, status, created_at) "
            "VALUES (:did, 'REBOOT', 'sent', NOW()) RETURNING id"
        ),
        {"did": device_id},
    )
    cmd_id = result.scalar_one()
    await db_session.commit()

    response = await client.post(
        "/iclock/devicecmd", params={"SN": "CMD-001"}, content=f"ID={cmd_id}&Return=0&CMD=REBOOT".encode()
    )

    assert response.text.strip() == "OK"
    row = await db_session.execute(
        text("SELECT status, result_code FROM device_commands WHERE id = :id"), {"id": cmd_id}
    )
    r = row.fetchone()
    assert r.status == "done"
    assert r.result_code == 0


@pytest.mark.asyncio
async def test_devicecmd_failure_marks_command_error(client, db_session):
    device_id = await _insert_device(db_session, serial="CMD-002")
    result = await db_session.execute(
        text(
            "INSERT INTO device_commands (device_id, command_text, status, created_at) "
            "VALUES (:did, 'REBOOT', 'sent', NOW()) RETURNING id"
        ),
        {"did": device_id},
    )
    cmd_id = result.scalar_one()
    await db_session.commit()

    response = await client.post(
        "/iclock/devicecmd", params={"SN": "CMD-002"}, content=f"ID={cmd_id}&Return=1&CMD=REBOOT".encode()
    )

    assert response.text.strip() == "OK"
    row = await db_session.execute(text("SELECT status FROM device_commands WHERE id = :id"), {"id": cmd_id})
    assert row.scalar_one() == "error"


@pytest.mark.asyncio
async def test_devicecmd_rejects_command_belonging_to_another_device(client, db_session):
    device_a = await _insert_device(db_session, serial="CMD-A", token="tokA")
    device_b = await _insert_device(db_session, serial="CMD-B", token="tokB")
    result = await db_session.execute(
        text(
            "INSERT INTO device_commands (device_id, command_text, status, created_at) "
            "VALUES (:did, 'REBOOT', 'sent', NOW()) RETURNING id"
        ),
        {"did": device_a},
    )
    cmd_id = result.scalar_one()
    await db_session.commit()

    # Device B tries to report a result for Device A's command -- must not be accepted.
    response = await client.post(
        "/iclock/devicecmd", params={"SN": "CMD-B"}, content=f"ID={cmd_id}&Return=0&CMD=REBOOT".encode()
    )

    assert response.text.strip() == "OK"  # protocol has no error path here, but state must not change
    row = await db_session.execute(text("SELECT status FROM device_commands WHERE id = :id"), {"id": cmd_id})
    assert row.scalar_one() == "sent"  # unchanged

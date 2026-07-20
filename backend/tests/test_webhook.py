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

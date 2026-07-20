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

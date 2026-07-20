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

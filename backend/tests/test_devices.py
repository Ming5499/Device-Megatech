import asyncio
import socket
import uuid

import pytest
from sqlalchemy import text

from app.core.security import hash_password


async def _insert_device(db_session, serial, ip_address, port):
    # Bypasses DeviceCreate's loopback/link-local/multicast validation on purpose --
    # this helper exists specifically for ping tests, which need a real listener on
    # 127.0.0.1 to simulate "device is reachable" without a second machine. Real
    # devices can never legitimately be created with such an address via the API.
    device_id = str(uuid.uuid4())
    await db_session.execute(
        text(
            "INSERT INTO devices (id, name, serial_number, device_token, ip_address, port, last_attlog_stamp, is_active) "
            "VALUES (:id, 'Test', :serial, 'tok', :ip, :port, 0, true)"
        ),
        {"id": device_id, "serial": serial, "ip": ip_address, "port": port},
    )
    await db_session.commit()
    return device_id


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
    return resp.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_create_device_generates_token(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")

    response = await client.post(
        "/api/devices",
        json={"name": "ZKT-CongChinh", "serial_number": "ABC12345", "ip_address": "192.168.1.100", "port": 4370},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert len(body["device_token"]) == 64
    assert "setup_instructions" in body


@pytest.mark.asyncio
async def test_create_device_duplicate_serial_returns_409(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    await client.post(
        "/api/devices", json={"name": "A", "serial_number": "DUP001"}, headers={"Authorization": f"Bearer {token}"}
    )

    response = await client.post(
        "/api/devices", json={"name": "B", "serial_number": "DUP001"}, headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "SERIAL_EXISTS"


@pytest.mark.asyncio
async def test_create_device_invalid_office_id_returns_404(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")

    response = await client.post(
        "/api/devices",
        json={"name": "A", "serial_number": "NOOFFICE001", "office_id": str(uuid.uuid4())},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "OFFICE_NOT_FOUND"


@pytest.mark.asyncio
async def test_create_device_port_out_of_range_returns_422(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")

    response = await client.post(
        "/api/devices",
        json={"name": "A", "serial_number": "BADPORT001", "port": 70000},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_device_loopback_ip_returns_422(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")

    response = await client.post(
        "/api/devices",
        json={"name": "A", "serial_number": "LOOPBACK001", "ip_address": "127.0.0.1"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_device_private_lan_ip_is_allowed(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")

    response = await client.post(
        "/api/devices",
        json={"name": "A", "serial_number": "LAN001", "ip_address": "10.0.5.20"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200


@pytest.mark.asyncio
async def test_list_devices_shows_offline_status_by_default(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    await client.post(
        "/api/devices", json={"name": "A", "serial_number": "STATUS001"}, headers={"Authorization": f"Bearer {token}"}
    )

    response = await client.get("/api/devices", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    devices = response.json()["data"]
    assert any(d["serial_number"] == "STATUS001" and d["status"] == "offline" for d in devices)


@pytest.mark.asyncio
async def test_list_devices_employee_role_forbidden(client, db_session):
    token = await _login_as(client, db_session, "emp@company.com", role="EMPLOYEE")

    response = await client.get("/api/devices", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403


def _local_lan_ip() -> str:
    # ping_device() refuses loopback/link-local addresses (SSRF hardening), so this test
    # can't bind its fake listener to 127.0.0.1 -- it needs a real address in a range the
    # app actually allows. A UDP "connect" performs a routing lookup without sending any
    # packet, which is enough to discover the machine's real LAN-facing address.
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    finally:
        s.close()


@pytest.mark.asyncio
async def test_ping_reachable_device_returns_latency(client, db_session):
    # client_connected_cb must close the writer -- on Windows, a connection whose
    # server side never closes leaves server.wait_closed() (in the finally block
    # below) hanging forever (confirmed via isolated repro; ping_device() itself
    # is unaffected -- the client side connects and closes cleanly).
    lan_ip = _local_lan_ip()
    server = await asyncio.start_server(lambda r, w: w.close(), lan_ip, 0)
    port = server.sockets[0].getsockname()[1]

    try:
        token = await _login_as(client, db_session, "director@company.com")
        device_id = await _insert_device(db_session, "PING-OK", lan_ip, port)

        response = await client.post(f"/api/devices/{device_id}/ping", headers={"Authorization": f"Bearer {token}"})

        assert response.status_code == 200
        body = response.json()["data"]
        assert body["reachable"] is True
        assert body["latency_ms"] >= 0
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_ping_unreachable_device_returns_503(client, db_session):
    # Uses a real LAN address (not loopback) with a privileged, almost-never-listening
    # port so this actually exercises the connection-refused path in ping_device(),
    # distinct from test_create_device_loopback_ip_returns_422's IP-range block.
    token = await _login_as(client, db_session, "director@company.com")
    device_id = await _insert_device(db_session, "PING-FAIL", _local_lan_ip(), 1)

    response = await client.post(f"/api/devices/{device_id}/ping", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 503
    body = response.json()["data"]
    assert body["reachable"] is False

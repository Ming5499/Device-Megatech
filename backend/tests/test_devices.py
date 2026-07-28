import asyncio
import socket
import uuid

import pytest
from sqlalchemy import text

from app.core.security import hash_password


async def _insert_device(db_session, serial, ip_address, port):
    # Bypasses the POST /api/devices endpoint on purpose -- used by the ping tests so
    # they stay decoupled from device-creation business rules and can focus purely on
    # ping_device()'s own TCP-reachability behavior.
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


async def _insert_device_event(db_session, device_id, event_time_utc, device_user_id="10001"):
    await db_session.execute(
        text(
            "INSERT INTO device_events (id, device_id, device_user_id, event_type, event_time, raw_payload, processed) "
            "VALUES (:id, :device_id, :duid, 'checkin', :etime, '{}'::jsonb, false)"
        ),
        {"id": str(uuid.uuid4()), "device_id": device_id, "duid": device_user_id, "etime": event_time_utc},
    )
    await db_session.commit()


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


@pytest.mark.asyncio
async def test_sync_time_queues_command(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    create_resp = await client.post(
        "/api/devices", json={"name": "A", "serial_number": "SYNC-TIME-01"}, headers={"Authorization": f"Bearer {token}"}
    )
    device_id = create_resp.json()["data"]["id"]

    response = await client.post(
        f"/api/devices/{device_id}/sync-time", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    body = response.json()["data"]
    assert "command_id" in body
    assert "server_time" in body


@pytest.mark.asyncio
async def test_sync_users_queues_one_command_per_active_employee(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    create_resp = await client.post(
        "/api/devices", json={"name": "A", "serial_number": "SYNC-USERS-01"}, headers={"Authorization": f"Bearer {token}"}
    )
    device_id = create_resp.json()["data"]["id"]

    await client.post(
        "/api/employees",
        json={
            "full_name": "Emp A", "email": "empa@company.com", "password": "x", "role": "EMPLOYEE",
            "device_user_id": "10001",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    await client.post(
        "/api/employees",
        json={
            "full_name": "Emp B", "email": "empb@company.com", "password": "x", "role": "EMPLOYEE",
            "device_user_id": "10002",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    response = await client.post(
        f"/api/devices/{device_id}/sync-users", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    # At least the 2 employees just created (director@company.com has no device_user_id, not counted)
    assert response.json()["data"]["queued_commands"] >= 2


@pytest.mark.asyncio
async def test_device_events_list_empty_initially(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    create_resp = await client.post(
        "/api/devices", json={"name": "A", "serial_number": "EVENTS-01"}, headers={"Authorization": f"Bearer {token}"}
    )
    device_id = create_resp.json()["data"]["id"]

    response = await client.get(
        f"/api/devices/{device_id}/events", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["data"] == []


@pytest.mark.asyncio
async def test_device_events_filters_by_from_to_date_range(client, db_session):
    from datetime import datetime, timezone

    token = await _login_as(client, db_session, "director@company.com")
    create_resp = await client.post(
        "/api/devices", json={"name": "A", "serial_number": "EVENTS-03"}, headers={"Authorization": f"Bearer {token}"}
    )
    device_id = create_resp.json()["data"]["id"]

    # Vietnam-local (UTC+7) calendar days: 2026-07-18, -19, -20. VN 00:30 on the 19th is
    # still 2026-07-18 17:30 UTC -- this exercises the local-day boundary, not just UTC.
    await _insert_device_event(db_session, device_id, datetime(2026, 7, 18, 10, 0, tzinfo=timezone.utc))
    await _insert_device_event(db_session, device_id, datetime(2026, 7, 18, 17, 30, tzinfo=timezone.utc))
    await _insert_device_event(db_session, device_id, datetime(2026, 7, 20, 10, 0, tzinfo=timezone.utc))

    response = await client.get(
        f"/api/devices/{device_id}/events",
        params={"from": "2026-07-19", "to": "2026-07-19"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    events = response.json()["data"]
    assert len(events) == 1
    assert events[0]["event_time"] == "2026-07-18T17:30:00+00:00"


@pytest.mark.asyncio
async def test_device_events_invalid_date_format_returns_422(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    create_resp = await client.post(
        "/api/devices", json={"name": "A", "serial_number": "EVENTS-04"}, headers={"Authorization": f"Bearer {token}"}
    )
    device_id = create_resp.json()["data"]["id"]

    response = await client.get(
        f"/api/devices/{device_id}/events",
        params={"from": "not-a-date"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_device_events_per_page_over_limit_returns_422(client, db_session):
    token = await _login_as(client, db_session, "director@company.com")
    create_resp = await client.post(
        "/api/devices", json={"name": "A", "serial_number": "EVENTS-02"}, headers={"Authorization": f"Bearer {token}"}
    )
    device_id = create_resp.json()["data"]["id"]

    response = await client.get(
        f"/api/devices/{device_id}/events",
        params={"per_page": 100000},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_update_device_changes_fields(client, db_session):
    token = await _login_as(client, db_session, "director-patch1@company.com")
    create_resp = await client.post(
        "/api/devices",
        json={"name": "ZKT-Old", "serial_number": "PATCH001", "ip_address": "192.168.1.50", "port": 4370},
        headers={"Authorization": f"Bearer {token}"},
    )
    device_id = create_resp.json()["data"]["id"]

    response = await client.patch(
        f"/api/devices/{device_id}",
        json={"name": "ZKT-New", "ip_address": "192.168.1.99", "comm_key": 123456},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200

    list_resp = await client.get("/api/devices", headers={"Authorization": f"Bearer {token}"})
    device = next(d for d in list_resp.json()["data"] if d["id"] == device_id)
    assert device["name"] == "ZKT-New"
    assert device["ip_address"] == "192.168.1.99"
    assert device["comm_key"] == 123456
    assert device["port"] == 4370  # không gửi lên -- giữ nguyên


@pytest.mark.asyncio
async def test_update_device_rejects_hr(client, db_session):
    director_token = await _login_as(client, db_session, "director-patch2@company.com")
    create_resp = await client.post(
        "/api/devices",
        json={"name": "ZKT-Guard", "serial_number": "PATCH002", "port": 4370},
        headers={"Authorization": f"Bearer {director_token}"},
    )
    device_id = create_resp.json()["data"]["id"]

    hr_token = await _login_as(client, db_session, "hr-patch2@company.com", role="HR")
    response = await client.patch(
        f"/api/devices/{device_id}",
        json={"name": "Hacked"},
        headers={"Authorization": f"Bearer {hr_token}"},
    )
    assert response.status_code == 403

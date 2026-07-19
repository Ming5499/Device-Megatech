import uuid
from datetime import datetime, timezone, date

import pytest
from sqlalchemy import text

from app.models.device import Device
from app.models.device_event import DeviceEvent
from app.models.device_command import DeviceCommand
from app.models.attendance_record import AttendanceRecord


@pytest.mark.asyncio
async def test_device_model_maps_to_devices_table(db_session):
    device_id = uuid.uuid4()
    await db_session.execute(
        text(
            "INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
            "VALUES (:id, 'ZKT-Test', 'SN-TEST-001', 'tok123', 4370, 0, true)"
        ),
        {"id": device_id},
    )
    result = await db_session.execute(text("SELECT id FROM devices WHERE id = :id"), {"id": device_id})
    assert result.scalar_one() == device_id

    device = await db_session.get(Device, device_id)
    assert device.name == "ZKT-Test"
    assert device.serial_number == "SN-TEST-001"
    assert device.is_active is True


@pytest.mark.asyncio
async def test_device_event_model_maps_to_device_events_table(db_session):
    device_id = uuid.uuid4()
    event_id = uuid.uuid4()

    # Create a device first
    await db_session.execute(
        text(
            "INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
            "VALUES (:id, 'ZKT-Test', 'SN-TEST-001', 'tok123', 4370, 0, true)"
        ),
        {"id": device_id},
    )

    # Create a device event
    await db_session.execute(
        text(
            "INSERT INTO device_events (id, device_id, device_user_id, event_type, event_time, raw_payload, processed) "
            "VALUES (:id, :dev_id, 'user123', 'checkin', NOW(), '{}', false)"
        ),
        {"id": event_id, "dev_id": device_id},
    )

    event = await db_session.get(DeviceEvent, event_id)
    assert event.device_id == device_id
    assert event.device_user_id == "user123"
    assert event.event_type == "checkin"
    assert event.processed is False


@pytest.mark.asyncio
async def test_device_command_model_maps_to_device_commands_table(db_session):
    device_id = uuid.uuid4()

    # Create a device first
    await db_session.execute(
        text(
            "INSERT INTO devices (id, name, serial_number, device_token, port, last_attlog_stamp, is_active) "
            "VALUES (:id, 'ZKT-Test', 'SN-TEST-001', 'tok123', 4370, 0, true)"
        ),
        {"id": device_id},
    )

    # Create a device command
    result = await db_session.execute(
        text(
            "INSERT INTO device_commands (device_id, command_text, status) "
            "VALUES (:dev_id, 'RESTART', 'pending') RETURNING id"
        ),
        {"dev_id": device_id},
    )
    cmd_id = result.scalar_one()

    command = await db_session.get(DeviceCommand, cmd_id)
    assert command.device_id == device_id
    assert command.command_text == "RESTART"
    assert command.status == "pending"


@pytest.mark.asyncio
async def test_attendance_record_model_maps_to_attendance_records_table(db_session):
    emp_id = uuid.uuid4()
    shift_id = uuid.uuid4()
    record_id = uuid.uuid4()

    # Create employee and shift first
    await db_session.execute(
        text(
            "INSERT INTO employees (id, full_name, email, password_hash, role) "
            "VALUES (:id, 'Test User', 'test@company.com', 'hash', 'EMPLOYEE')"
        ),
        {"id": emp_id},
    )
    await db_session.execute(
        text(
            "INSERT INTO shifts (id, name, start_time, end_time) "
            "VALUES (:id, 'Day Shift', '08:00', '17:00')"
        ),
        {"id": shift_id},
    )

    # Create attendance record
    await db_session.execute(
        text(
            "INSERT INTO attendance_records (id, employee_id, shift_id, date, status, type) "
            "VALUES (:id, :emp, :shift, :d, 'on_time', 'onsite')"
        ),
        {"id": record_id, "emp": emp_id, "shift": shift_id, "d": date(2026, 7, 20)},
    )

    record = await db_session.get(AttendanceRecord, record_id)
    assert record.employee_id == emp_id
    assert record.shift_id == shift_id
    assert record.date == date(2026, 7, 20)
    assert record.status == "on_time"
    assert record.type == "onsite"

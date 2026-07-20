import asyncio
import ipaddress
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.device import Device
from app.models.device_command import DeviceCommand
from app.models.device_event import DeviceEvent
from app.models.employee import Employee
from app.models.office import Office
from app.schemas.device import _is_device_address

ONLINE_THRESHOLD = timedelta(minutes=2)


async def list_devices(db: AsyncSession, is_active: bool = True) -> list[Device]:
    result = await db.execute(select(Device).where(Device.is_active == is_active).order_by(Device.name))
    return list(result.scalars().all())


async def create_device(
    db: AsyncSession, name: str, serial_number: str, office_id: str | None, ip_address: str | None, port: int
) -> Device:
    if office_id is not None:
        office = await db.get(Office, office_id)
        if office is None:
            raise AppError(404, "OFFICE_NOT_FOUND", "Không tìm thấy cơ sở")

    device = Device(
        id=uuid.uuid4(),
        name=name,
        serial_number=serial_number,
        device_token=secrets.token_hex(32),
        office_id=office_id,
        ip_address=ip_address,
        port=port,
        last_attlog_stamp=0,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(device)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if "uq_devices_serial" in str(exc.orig):
            raise AppError(409, "SERIAL_EXISTS", "Serial number đã tồn tại")
        raise
    await db.refresh(device)
    return device


async def get_device_or_404(db: AsyncSession, device_id: str) -> Device:
    device = await db.get(Device, device_id)
    if device is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy thiết bị")
    return device


def _compute_status(device: Device) -> str:
    if device.last_online_at is None:
        return "offline"
    return "online" if datetime.now(timezone.utc) - device.last_online_at < ONLINE_THRESHOLD else "offline"


async def to_device_out(db: AsyncSession, device: Device) -> dict:
    office = None
    if device.office_id:
        office_row = await db.get(Office, device.office_id)
        if office_row:
            office = {"id": str(office_row.id), "name": office_row.name}
    return {
        "id": str(device.id),
        "name": device.name,
        "serial_number": device.serial_number,
        "ip_address": str(device.ip_address) if device.ip_address else None,
        "port": device.port,
        "office": office,
        "last_online_at": device.last_online_at.isoformat() if device.last_online_at else None,
        "status": _compute_status(device),
        "firmware_version": device.firmware_version,
    }


def _is_pingable_address(ip_address) -> bool:
    try:
        ip = ipaddress.ip_address(str(ip_address))
    except ValueError:
        return False
    return _is_device_address(ip)


async def ping_device(device: Device, timeout: float = 3.0) -> tuple[bool, float | None]:
    # Defense in depth: DeviceCreate already rejects loopback/link-local/multicast at
    # input time, but this re-checks before opening any socket in case ip_address ever
    # reaches the DB another way (a future update endpoint, direct DB edit, seed data).
    if not device.ip_address or not _is_pingable_address(device.ip_address):
        return False, None
    start = time.monotonic()
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(str(device.ip_address), device.port), timeout=timeout
        )
        latency_ms = (time.monotonic() - start) * 1000
        writer.close()
        await writer.wait_closed()
        return True, round(latency_ms, 1)
    except (OSError, asyncio.TimeoutError):
        return False, None


async def enqueue_command(db: AsyncSession, device_id: str, command_text: str) -> DeviceCommand:
    cmd = DeviceCommand(
        device_id=device_id,
        command_text=command_text,
        status="pending",
        created_at=datetime.now(timezone.utc),
    )
    db.add(cmd)
    await db.flush()
    return cmd


async def sync_device_time(db: AsyncSession, device_id: str) -> DeviceCommand:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    cmd = await enqueue_command(db, device_id, f"DATE TIME:{now_str}")
    await db.commit()
    return cmd


async def sync_user_to_device(db: AsyncSession, device_id: str, employee: Employee) -> DeviceCommand:
    command_text = (
        f"DATA SETUP User\n"
        f"Pin={employee.device_user_id}\tName={employee.full_name}\t"
        f"Password=\tCard=0\tGroup=1\tTimeZone=0\tPrivelege=0\tVerify=0"
    )
    return await enqueue_command(db, device_id, command_text)


async def sync_all_users_to_device(db: AsyncSession, device_id: str) -> int:
    result = await db.execute(
        select(Employee).where(Employee.is_active == True, Employee.device_user_id.is_not(None))  # noqa: E712
    )
    employees = result.scalars().all()
    for employee in employees:
        await sync_user_to_device(db, device_id, employee)
    await db.commit()
    return len(employees)


async def list_device_events(
    db: AsyncSession, device_id: str, processed: bool | None = None, page: int = 1, per_page: int = 50
) -> list[DeviceEvent]:
    stmt = select(DeviceEvent).where(DeviceEvent.device_id == device_id)
    if processed is not None:
        stmt = stmt.where(DeviceEvent.processed == processed)
    stmt = stmt.order_by(DeviceEvent.event_time.desc()).offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def to_device_event_out(db: AsyncSession, event: DeviceEvent) -> dict:
    emp_result = await db.execute(
        select(Employee).where(Employee.device_user_id == event.device_user_id)
    )
    employee = emp_result.scalar_one_or_none()
    return {
        "id": str(event.id),
        "device_user_id": event.device_user_id,
        "employee_name": employee.full_name if employee else None,
        "event_type": event.event_type,
        "event_time": event.event_time.isoformat(),
        "verify_mode": event.verify_mode,
        "processed": event.processed,
    }

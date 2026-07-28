import asyncio
import ipaddress
import logging
import secrets
import time
import uuid
from datetime import date as date_type, datetime, time as time_type, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import BackgroundTasks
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
from app.services import zk_tcp_client

logger = logging.getLogger(__name__)

ONLINE_THRESHOLD = timedelta(minutes=2)
# docs/decisions.md (2026-07-19, [backend, jobs]): device timestamps are Vietnam local
# time (UTC+7), matching the ADMS handshake's TimeZone=7 -- "from"/"to" date-range
# filters on this endpoint are calendar days in that timezone, not UTC.
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _day_bounds_utc(d: date_type) -> tuple[datetime, datetime]:
    start_local = datetime.combine(d, time_type.min, tzinfo=VN_TZ)
    return start_local.astimezone(timezone.utc), (start_local + timedelta(days=1)).astimezone(timezone.utc)


async def list_devices(db: AsyncSession, is_active: bool = True) -> list[Device]:
    result = await db.execute(select(Device).where(Device.is_active == is_active).order_by(Device.name))
    return list(result.scalars().all())


async def create_device(
    db: AsyncSession, name: str, serial_number: str, office_id: str | None, ip_address: str | None,
    port: int, comm_key: int = 0,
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
        comm_key=comm_key,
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


async def update_device(db: AsyncSession, device_id: str, **fields) -> Device:
    device = await get_device_or_404(db, device_id)
    if "office_id" in fields and fields["office_id"] is not None:
        office = await db.get(Office, fields["office_id"])
        if office is None:
            raise AppError(404, "OFFICE_NOT_FOUND", "Không tìm thấy cơ sở")
    for key, value in fields.items():
        if value is not None:
            setattr(device, key, value)
    device.updated_at = datetime.now(timezone.utc)
    await db.commit()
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
        "comm_key": device.comm_key,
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
    # DATA SETUP User / Password=/Group=/TimeZone=/Privelege= was the original (unverified,
    # community-sourced) guess -- confirmed wrong against a real SenseFace 4A on 2026-07-28
    # (device returned Return!=0 for every attempt, no user appeared on-device). Switched to
    # the standard ADMS DATA UPDATE USERINFO field names (Passwd/Grp/TZ/Pri/ViceCard). See
    # docs/decisions.md.
    command_text = (
        f"DATA UPDATE USERINFO "
        f"PIN={employee.device_user_id}\tName={employee.full_name}\t"
        f"Pri=0\tPasswd=\tCard=\tGrp=1\tTZ=0\tVerify=0\tViceCard="
    )
    return await enqueue_command(db, device_id, command_text)


def _run_enrollment_and_log(ip: str, port: int, comm_key: int, device_user_id: str, biometric_type: str) -> None:
    """Chạy ở background task (sau khi response đã trả về cho web) -- enroll_user() của
    pyzk block đồng bộ suốt chu trình quét (tới ~3 phút, xác nhận qua đọc mã nguồn pyzk
    ở Task 3), nên không thể await trực tiếp trong request handler. Kết quả thật của việc
    đăng ký (thành công hay không) không trả về được cho web nữa -- chỉ log phía server.
    Tín hiệu thành công thật sự là employees.fingerprint_enrolled_at được set qua kênh
    ADMS FP push riêng (_handle_biometric_enrollment_push trong webhook.py), độc lập với
    lệnh TCP này."""
    result = zk_tcp_client.trigger_enrollment(ip, port, comm_key, device_user_id, biometric_type)
    if not result.ok:
        logger.error(
            "Biometric enrollment trigger failed for device_user_id=%s (%s): %s",
            device_user_id, biometric_type, result.error,
        )


async def start_biometric_enrollment(
    db: AsyncSession, background_tasks: BackgroundTasks, device_id: str, employee: Employee, biometric_type: str
) -> None:
    if not employee.device_user_id:
        raise AppError(400, "NO_DEVICE_USER_ID", "Nhân viên chưa có Mã nhân viên (Device User ID)")
    if biometric_type != "fingerprint":
        # pyzk (thư viện TCP/SDK đang dùng) không hỗ trợ enroll khuôn mặt -- xác nhận qua
        # đọc mã nguồn pyzk ở Task 3, không phải giả định. Từ chối ngay, đồng bộ, TRƯỚC khi
        # queue background task -- không có lý do gì để chạy nền một việc chắc chắn thất bại.
        raise AppError(400, "BIOMETRIC_TYPE_NOT_SUPPORTED", "Loại sinh trắc học này chưa được hỗ trợ kích hoạt từ xa")
    device = await get_device_or_404(db, device_id)
    if not device.ip_address:
        raise AppError(400, "NO_IP_ADDRESS", "Thiết bị chưa có địa chỉ IP")
    background_tasks.add_task(
        _run_enrollment_and_log,
        str(device.ip_address), device.port, device.comm_key, employee.device_user_id, biometric_type,
    )


async def remove_user_from_device(
    db: AsyncSession, device_id: str, employee: Employee
) -> zk_tcp_client.EnrollResult:
    if not employee.device_user_id:
        raise AppError(400, "NO_DEVICE_USER_ID", "Nhân viên chưa có Mã nhân viên (Device User ID)")
    device = await get_device_or_404(db, device_id)
    if not device.ip_address:
        raise AppError(400, "NO_IP_ADDRESS", "Thiết bị chưa có địa chỉ IP")
    result = await asyncio.to_thread(
        zk_tcp_client.delete_user,
        str(device.ip_address), device.port, device.comm_key, employee.device_user_id,
    )
    if not result.ok:
        raise AppError(502, "REMOVE_FAILED", result.error)
    return result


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
    db: AsyncSession,
    device_id: str,
    processed: bool | None = None,
    from_date: date_type | None = None,
    to_date: date_type | None = None,
    page: int = 1,
    per_page: int = 50,
) -> list[DeviceEvent]:
    stmt = select(DeviceEvent).where(DeviceEvent.device_id == device_id)
    if processed is not None:
        stmt = stmt.where(DeviceEvent.processed == processed)
    if from_date is not None:
        start_utc, _ = _day_bounds_utc(from_date)
        stmt = stmt.where(DeviceEvent.event_time >= start_utc)
    if to_date is not None:
        _, end_utc = _day_bounds_utc(to_date)
        stmt = stmt.where(DeviceEvent.event_time < end_utc)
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

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.config import settings
from app.models.attendance_record import AttendanceRecord
from app.models.department import Department
from app.models.device import Device
from app.models.device_event import DeviceEvent
from app.models.employee import Employee
from app.models.kiosk_token import KioskToken
from app.models.visitor_log import VisitorLog


async def create_kiosk_token(db: AsyncSession, device_id: str, office_id: str | None, created_by: str) -> dict:
    device = await db.get(Device, device_id)
    if device is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy thiết bị")

    resolved_office_id = office_id or (str(device.office_id) if device.office_id else None)
    token = str(uuid.uuid4())
    kiosk = KioskToken(
        id=uuid.uuid4(),
        token=token,
        device_id=device_id,
        office_id=resolved_office_id,
        created_by=created_by,
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    db.add(kiosk)
    await db.commit()

    base_url = settings.frontend_origin
    return {"kiosk_token": token, "setup_url": f"{base_url}/kiosk?t={token}"}


async def validate_and_touch_kiosk_token(db: AsyncSession, raw_token: str | None) -> KioskToken:
    if not raw_token:
        raise AppError(401, "INVALID_KIOSK_TOKEN", "Kiosk token không hợp lệ")

    kiosk = (
        await db.execute(select(KioskToken).where(KioskToken.token == raw_token))
    ).scalar_one_or_none()
    if kiosk is None or not kiosk.is_active:
        raise AppError(401, "INVALID_KIOSK_TOKEN", "Kiosk token không hợp lệ hoặc đã bị vô hiệu hóa")

    kiosk.last_used_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(kiosk)
    return kiosk


STATUS_LABELS = {"on_time": "Đúng giờ", "late": "Muộn", "absent": "Vắng", "incomplete": "Chưa hoàn tất"}


async def get_recent_events(db: AsyncSession, kiosk: KioskToken, limit: int = 20) -> list[dict]:
    rows = (
        await db.execute(
            select(DeviceEvent, AttendanceRecord, Employee, Department)
            .join(AttendanceRecord, AttendanceRecord.source_event_id == DeviceEvent.id)
            .join(Employee, Employee.id == AttendanceRecord.employee_id)
            .outerjoin(Department, Department.id == Employee.department_id)
            .where(DeviceEvent.device_id == kiosk.device_id)
            .order_by(DeviceEvent.event_time.desc())
            .limit(limit)
        )
    ).all()
    return [
        {
            "employee_name": emp.full_name,
            "photo_url": emp.photo_url,
            "department": dept.name if dept else None,
            "check_in_time": rec.check_in_time.isoformat() if rec.check_in_time else None,
            "status": rec.status,
            "status_label": STATUS_LABELS.get(rec.status, rec.status),
            "verify_mode": event.verify_mode,
        }
        for event, rec, emp, dept in rows
    ]


async def list_kiosk_employees(db: AsyncSession, q: str | None) -> list[dict]:
    stmt = select(Employee, Department).outerjoin(Department, Department.id == Employee.department_id).where(
        Employee.is_active == True  # noqa: E712
    )
    if q:
        stmt = stmt.where(Employee.full_name.ilike(f"%{q}%"))
    rows = (await db.execute(stmt)).all()
    return [
        {"id": str(emp.id), "full_name": emp.full_name, "photo_url": emp.photo_url, "department": dept.name if dept else None}
        for emp, dept in rows
    ]


async def create_visitor_log(
    db: AsyncSession, kiosk: KioskToken, visitor_name: str, id_number: str | None,
    vehicle_plate: str | None, purpose: str | None
) -> dict:
    log = VisitorLog(
        id=uuid.uuid4(),
        kiosk_token_id=kiosk.id,
        device_id=kiosk.device_id,
        office_id=kiosk.office_id,
        visitor_name=visitor_name,
        id_number=id_number,
        vehicle_plate=vehicle_plate,
        purpose=purpose,
        created_at=datetime.now(timezone.utc),
    )
    db.add(log)
    await db.commit()
    await db.refresh(log)
    return {"id": str(log.id), "logged_at": log.created_at.isoformat()}

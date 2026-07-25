import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.config import settings
from app.models.attendance_record import AttendanceRecord
from app.models.company import Company
from app.models.department import Department
from app.models.device import Device
from app.models.device_event import DeviceEvent
from app.models.employee import Employee
from app.models.kiosk_token import KioskToken
from app.models.shift import Shift
from app.models.visitor_log import VisitorLog
from app.services.attendance_service import VN_TZ, calculate_status, _find_attendance_record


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
    results = []
    any_acknowledged = False
    for event, rec, emp, dept in rows:
        item = {
            "employee_name": emp.full_name,
            "photo_url": emp.photo_url,
            "department": dept.name if dept else None,
            "check_in_time": rec.check_in_time.isoformat() if rec.check_in_time else None,
            "status": rec.status,
            "status_label": STATUS_LABELS.get(rec.status, rec.status),
            "verify_mode": event.verify_mode,
        }
        if emp.attention_note and emp.attention_note_acknowledged_at is None:
            item["attention_note"] = emp.attention_note
            emp.attention_note_acknowledged_at = datetime.now(timezone.utc)
            any_acknowledged = True
        results.append(item)
    if any_acknowledged:
        await db.commit()
    return results


async def list_kiosk_employees(db: AsyncSession, kiosk: KioskToken, q: str | None) -> list[dict]:
    if q is None or len(q.strip()) < 2:
        return []
    if kiosk.office_id is None:
        # A kiosk with no office assigned can't be scoped to anyone -- fail
        # closed rather than silently exposing the full company roster.
        return []
    stmt = (
        select(Employee, Department)
        .outerjoin(Department, Department.id == Employee.department_id)
        .where(
            Employee.is_active == True,  # noqa: E712
            Employee.office_id == kiosk.office_id,
            Employee.full_name.ilike(f"%{q}%"),
        )
        .limit(20)
    )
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


async def kiosk_manual_attendance(db: AsyncSession, kiosk: KioskToken, employee_id: str, action: str) -> dict:
    employee = await db.get(Employee, employee_id)
    if (
        employee is None
        or not employee.is_active
        or kiosk.office_id is None
        or employee.office_id != kiosk.office_id
    ):
        # Same NOT_FOUND for "doesn't exist" and "belongs to another office" --
        # a kiosk must never be able to distinguish (or act on) an employee
        # outside its own office_id scope.
        raise AppError(404, "NOT_FOUND", "Không tìm thấy nhân viên hoặc đã bị vô hiệu hóa")
    if employee.shift_id is None:
        raise AppError(404, "NOT_FOUND", "Nhân viên chưa được gán ca làm")

    shift = await db.get(Shift, employee.shift_id)
    now = datetime.now(timezone.utc)
    today = now.astimezone(VN_TZ).date()

    record = await _find_attendance_record(db, employee.id, shift.id, today)
    if record is None and shift.is_overnight:
        prev_day = today - timedelta(days=1)
        prev_record = await _find_attendance_record(db, employee.id, shift.id, prev_day)
        if prev_record is not None:
            record = prev_record
            today = prev_day

    if action == "check_in":
        if record is not None and record.check_in_time is not None:
            raise AppError(409, "ALREADY_CHECKED_IN", "Nhân viên đã check-in trong ca hôm nay")
        is_new = record is None
        if is_new:
            record = AttendanceRecord(
                id=uuid.uuid4(), employee_id=employee.id, shift_id=shift.id, date=today,
                check_in_time=now, type="manual", status=calculate_status(now, None, today, shift),
                created_at=now, updated_at=now,
            )
            db.add(record)
        else:
            record.check_in_time = now
            record.type = "manual"
            record.status = calculate_status(now, record.check_out_time, record.date, shift)
            record.updated_at = now
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            if not is_new:
                raise
            existing = await _find_attendance_record(db, employee.id, shift.id, today)
            if existing.check_in_time is not None:
                raise AppError(409, "ALREADY_CHECKED_IN", "Nhân viên đã check-in trong ca hôm nay")
            existing.check_in_time = now
            existing.type = "manual"
            existing.status = calculate_status(now, existing.check_out_time, existing.date, shift)
            existing.updated_at = now
            record = existing
    else:
        if record is None or record.check_in_time is None:
            raise AppError(404, "NOT_CHECKED_IN", "Nhân viên chưa check-in, không thể check-out")
        if record.check_out_time is not None:
            raise AppError(409, "ALREADY_CHECKED_OUT", "Đã check-out trong ca hôm nay")
        record.check_out_time = now
        record.status = calculate_status(record.check_in_time, now, record.date, shift)
        record.updated_at = now

    attention_note = None
    if employee.attention_note and employee.attention_note_acknowledged_at is None:
        attention_note = employee.attention_note
        employee.attention_note_acknowledged_at = now
        db.add(employee)

    await db.commit()
    await db.refresh(record)
    result = {"id": str(record.id), "status": record.status, "type": record.type}
    if attention_note:
        result["attention_note"] = attention_note
    return result


async def get_company_info(db: AsyncSession) -> dict:
    result = (await db.execute(select(Company.name, Company.logo_url).limit(1))).first()
    if result is None:
        return {"name": None, "logo_url": None}
    return {"name": result.name, "logo_url": result.logo_url}

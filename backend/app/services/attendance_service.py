import math
import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import Request, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.models.audit_log import AuditLog
from app.models.attendance_record import AttendanceRecord
from app.models.checkin_location import CheckinLocation
from app.models.company import Company
from app.models.department import Department
from app.models.device import Device
from app.models.device_event import DeviceEvent
from app.models.employee import Employee
from app.models.office import Office
from app.models.shift import Shift
from app.services import upload_service
from app.services.holiday_service import is_holiday
from app.services.leave_request_service import get_employees_on_leave

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def calculate_status(
    check_in_time: datetime | None, check_out_time: datetime | None, record_date: date, shift: Shift
) -> str:
    if check_in_time is None:
        return "absent"
    if check_out_time is None:
        return "incomplete"

    shift_start_local = datetime.combine(record_date, shift.start_time, tzinfo=VN_TZ)
    deadline = shift_start_local + timedelta(minutes=shift.tolerance_minutes)

    return "on_time" if check_in_time <= deadline else "late"


def resolve_emp_scope(role: str, current_emp_id: str, requested_emp_id: str | None = None) -> str | None:
    if role in ("EMPLOYEE", "GUARD"):
        return current_emp_id
    return requested_emp_id


async def _attendance_rows_for_date(
    db: AsyncSession,
    query_date: date,
    dept_id: str | None = None,
    shift_id: str | None = None,
    emp_id: str | None = None,
) -> list[dict]:
    emp_stmt = select(Employee).where(Employee.is_active == True, Employee.shift_id.is_not(None))  # noqa: E712
    if dept_id is not None:
        emp_stmt = emp_stmt.where(Employee.department_id == dept_id)
    if shift_id is not None:
        emp_stmt = emp_stmt.where(Employee.shift_id == shift_id)
    if emp_id is not None:
        emp_stmt = emp_stmt.where(Employee.id == emp_id)
    employees = (await db.execute(emp_stmt)).scalars().all()
    if not employees:
        return []

    on_leave_emp_ids = await get_employees_on_leave(db, [e.id for e in employees], query_date)
    is_holiday_today = await is_holiday(db, query_date)

    dept_ids = {e.department_id for e in employees if e.department_id is not None}
    departments = (
        (await db.execute(select(Department).where(Department.id.in_(dept_ids)))).scalars().all() if dept_ids else []
    )
    dept_by_id = {d.id: d for d in departments}

    emp_ids = [e.id for e in employees]
    records = (
        await db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.employee_id.in_(emp_ids), AttendanceRecord.date == query_date
            )
        )
    ).scalars().all()
    records_by_emp: dict = {}
    for r in records:
        records_by_emp.setdefault(r.employee_id, []).append(r)

    # docs/fuwa_ams_erd.sql: attendance_records.shift_id is a snapshot of the shift in effect
    # at check-in time ("Không thay đổi khi ca bị sửa sau") -- it must NOT be re-resolved
    # against the employee's current shift assignment, which may have changed since. So shift
    # context comes from two different sources depending on whether a record exists: the
    # record's own shift_id when one exists, or the employee's current shift_id only when
    # deciding whether to synthesize "absent" for a day with no record at all.
    shift_ids = {e.shift_id for e in employees} | {r.shift_id for r in records}
    shifts = (await db.execute(select(Shift).where(Shift.id.in_(shift_ids)))).scalars().all() if shift_ids else []
    shift_by_id = {s.id: s for s in shifts}

    isoweekday = query_date.isoweekday()
    rows = []
    for emp in employees:
        dept = dept_by_id.get(emp.department_id) if emp.department_id else None
        employee_ref = {"id": str(emp.id), "full_name": emp.full_name, "department": dept.name if dept else None}
        emp_records = records_by_emp.get(emp.id)

        if emp_records:
            # A real record's existence is itself evidence the day was worked -- always shown,
            # regardless of the employee's *current* shift/working_days, using each record's
            # own snapshotted shift for display. uq_attendance_per_shift_day is unique per
            # (employee, shift, date), not per (employee, date), so more than one row per
            # employee per day is possible (e.g. reassigned to a different shift same day) --
            # each becomes its own row here rather than being collapsed to one.
            for record in emp_records:
                shift = shift_by_id.get(record.shift_id)
                shift_ref = {"name": shift.name, "start_time": shift.start_time.strftime("%H:%M")} if shift else None
                rows.append(
                    {
                        "id": str(record.id),
                        "employee": employee_ref,
                        "shift": shift_ref,
                        "date": query_date.isoformat(),
                        "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
                        "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
                        "status": record.status,
                        "type": record.type,
                        "review_status": record.review_status,
                    }
                )
        else:
            shift = shift_by_id.get(emp.shift_id)
            if shift is None or isoweekday not in shift.working_days:
                continue
            if is_holiday_today:
                synthesized_status = "holiday"
            elif emp.id in on_leave_emp_ids:
                synthesized_status = "on_leave"
            else:
                synthesized_status = "absent"
            rows.append(
                {
                    "id": None,
                    "employee": employee_ref,
                    "shift": {"name": shift.name, "start_time": shift.start_time.strftime("%H:%M")},
                    "date": query_date.isoformat(),
                    "check_in_time": None,
                    "check_out_time": None,
                    "status": synthesized_status,
                    "type": None,
                    "review_status": None,
                }
            )
    return rows


async def list_daily_attendance(
    db: AsyncSession,
    query_date: date,
    dept_id: str | None,
    shift_id: str | None,
    status: str | None,
    emp_id: str | None,
    page: int,
    per_page: int,
) -> tuple[list[dict], int]:
    rows = await _attendance_rows_for_date(db, query_date, dept_id=dept_id, shift_id=shift_id, emp_id=emp_id)
    if status is not None:
        rows = [r for r in rows if r["status"] == status]
    total = len(rows)
    start = (page - 1) * per_page
    return rows[start : start + per_page], total


async def get_calendar(
    db: AsyncSession, month: int, year: int, dept_id: str | None, shift_id: str | None, emp_id: str | None
) -> dict:
    first_day = date(year, month, 1)
    next_month_first = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    num_days = (next_month_first - first_day).days

    employees_map: dict[str, dict] = {}
    working_days_set: set[int] = set()

    for offset in range(num_days):
        day = first_day + timedelta(days=offset)
        rows = await _attendance_rows_for_date(db, day, dept_id=dept_id, shift_id=shift_id, emp_id=emp_id)
        for row in rows:
            working_days_set.add(day.day)
            emp_key = row["employee"]["id"]
            if emp_key not in employees_map:
                employees_map[emp_key] = {
                    "id": emp_key,
                    "full_name": row["employee"]["full_name"],
                    "department": row["employee"]["department"],
                    "shift": row["shift"]["name"],
                    "calendar": {},
                }
            employees_map[emp_key]["calendar"][day.isoformat()] = {"id": row["id"], "status": row["status"]}

    return {
        "month": month,
        "year": year,
        "working_days": sorted(working_days_set),
        "employees": list(employees_map.values()),
    }


async def get_attendance_detail(db: AsyncSession, record_id: str, current_role: str, current_emp_id: str) -> dict:
    record = await db.get(AttendanceRecord, record_id)
    if record is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy bản ghi chấm công")
    if current_role in ("EMPLOYEE", "GUARD") and str(record.employee_id) != current_emp_id:
        raise AppError(403, "FORBIDDEN", "Không có quyền xem bản ghi của người khác")

    employee = await db.get(Employee, record.employee_id)
    shift = await db.get(Shift, record.shift_id)
    device = None
    if record.source_event_id is not None:
        event = await db.get(DeviceEvent, record.source_event_id)
        if event is not None:
            device_row = await db.get(Device, event.device_id)
            if device_row is not None:
                device = {"id": str(device_row.id), "name": device_row.name}

    location = None
    if record.check_in_lat is not None:
        company = (await db.execute(select(Company).limit(1))).scalar_one()
        distance, matched_location = await find_nearest_location(db, float(record.check_in_lat), float(record.check_in_lng))
        # Mirror remote_checkin's gating: only surface matched_location as a real match when
        # the check-in was actually within radius -- otherwise it's just "nearest candidate",
        # which would mislead an HR reviewer deciding approve/reject on an out-of-range record.
        in_range = distance <= company.gps_radius_meters
        location = {
            "check_in_lat": float(record.check_in_lat),
            "check_in_lng": float(record.check_in_lng),
            "check_out_lat": float(record.check_out_lat) if record.check_out_lat is not None else None,
            "check_out_lng": float(record.check_out_lng) if record.check_out_lng is not None else None,
            "matched_location": matched_location if in_range else None,
            "distance_meters": round(distance) if distance != float("inf") else None,
            "gps_radius_meters": company.gps_radius_meters,
        }

    return {
        "id": str(record.id),
        "employee": {"id": str(employee.id), "full_name": employee.full_name},
        "shift": {
            "name": shift.name,
            "start_time": shift.start_time.strftime("%H:%M"),
            "end_time": shift.end_time.strftime("%H:%M"),
        },
        "date": record.date.isoformat(),
        "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
        "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
        "status": record.status,
        "type": record.type,
        "review_status": record.review_status,
        "check_in_photo_url": record.check_in_photo_url,
        "check_out_photo_url": record.check_out_photo_url,
        "device": device,
        "note": record.note,
        "location": location,
    }


async def write_audit_log(
    db: AsyncSession,
    table_name: str,
    record_id: str,
    action: str,
    old_values: dict | None,
    new_values: dict | None,
    changed_by: str,
    request: Request,
) -> None:
    log = AuditLog(
        id=uuid.uuid4(),
        table_name=table_name,
        record_id=record_id,
        action=action,
        old_values=old_values,
        new_values=new_values,
        changed_by=changed_by,
        changed_at=datetime.now(timezone.utc),
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    db.add(log)


async def update_attendance_record(
    db: AsyncSession,
    record_id: str,
    check_in_time: datetime | None,
    check_out_time: datetime | None,
    note: str | None,
    changed_by: str,
    request: Request,
) -> AttendanceRecord:
    record = await db.get(AttendanceRecord, record_id)
    if record is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy bản ghi chấm công")

    new_check_in = check_in_time if check_in_time is not None else record.check_in_time
    new_check_out = check_out_time if check_out_time is not None else record.check_out_time
    if new_check_in is not None and new_check_out is not None and new_check_in >= new_check_out:
        raise AppError(400, "INVALID_TIME_RANGE", "Giờ vào phải trước giờ ra")

    old_values = {
        "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
        "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
        "status": record.status,
        "note": record.note,
    }

    shift = await db.get(Shift, record.shift_id)
    record.check_in_time = new_check_in
    record.check_out_time = new_check_out
    if note is not None:
        record.note = note
    record.status = calculate_status(record.check_in_time, record.check_out_time, record.date, shift)
    record.updated_at = datetime.now(timezone.utc)

    new_values = {
        "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
        "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
        "status": record.status,
        "note": record.note,
    }

    await write_audit_log(
        db, "attendance_records", str(record.id), "UPDATE", old_values, new_values, changed_by, request
    )
    await db.commit()
    await db.refresh(record)
    return record


async def set_review_status(
    db: AsyncSession, record_id: str, review_status: str, changed_by: str, request: Request
) -> AttendanceRecord:
    if review_status not in ("approved", "rejected"):
        raise AppError(400, "INVALID_STATUS", "review_status phải là approved hoặc rejected")

    record = await db.get(AttendanceRecord, record_id)
    if record is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy bản ghi chấm công")

    old_values = {"review_status": record.review_status}
    record.review_status = review_status
    record.updated_at = datetime.now(timezone.utc)
    new_values = {"review_status": record.review_status}

    await write_audit_log(db, "attendance_records", str(record.id), "UPDATE", old_values, new_values, changed_by, request)
    await db.commit()
    await db.refresh(record)
    return record


async def create_manual_attendance(
    db: AsyncSession,
    employee_id: str,
    shift_id: str,
    record_date: date,
    check_in_time: datetime | None,
    check_out_time: datetime | None,
    note: str | None,
    changed_by: str,
    request: Request,
) -> AttendanceRecord:
    shift = await db.get(Shift, shift_id)
    if shift is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy ca làm")

    employee = await db.get(Employee, employee_id)
    if employee is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy nhân viên")

    if check_in_time is not None and check_out_time is not None and check_in_time >= check_out_time:
        raise AppError(400, "INVALID_TIME_RANGE", "Giờ vào phải trước giờ ra")

    status = calculate_status(check_in_time, check_out_time, record_date, shift)
    record = AttendanceRecord(
        id=uuid.uuid4(),
        employee_id=employee_id,
        shift_id=shift_id,
        date=record_date,
        check_in_time=check_in_time,
        check_out_time=check_out_time,
        status=status,
        type="manual",
        note=note,
        created_by=changed_by,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(record)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        if "uq_attendance_per_shift_day" in str(exc.orig):
            raise AppError(409, "DUPLICATE_RECORD", "Đã có bản ghi chấm công cho ca này trong ngày")
        raise

    await write_audit_log(
        db, "attendance_records", str(record.id), "INSERT", None, {"status": status, "type": "manual"}, changed_by, request
    )
    await db.commit()
    await db.refresh(record)
    return record


def haversine_distance_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    earth_radius_m = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return earth_radius_m * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


async def _find_attendance_record(db: AsyncSession, employee_id: str, shift_id: str, record_date: date) -> AttendanceRecord | None:
    result = await db.execute(
        select(AttendanceRecord).where(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.shift_id == shift_id,
            AttendanceRecord.date == record_date,
        )
    )
    return result.scalar_one_or_none()


async def find_nearest_location(db: AsyncSession, latitude: float, longitude: float) -> tuple[float, dict | None]:
    candidates: list[tuple[str, str, float, float]] = []

    offices = (await db.execute(select(Office).where(Office.is_active == True))).scalars().all()  # noqa: E712
    for o in offices:
        if o.latitude is not None and o.longitude is not None:
            candidates.append((o.name, "office", float(o.latitude), float(o.longitude)))

    locations = (
        await db.execute(select(CheckinLocation).where(CheckinLocation.approval_status == "approved"))
    ).scalars().all()
    for loc in locations:
        candidates.append((loc.name, "checkin_location", float(loc.latitude), float(loc.longitude)))

    if not candidates:
        return float("inf"), None

    name, loc_type, lat, lng = min(
        candidates, key=lambda c: haversine_distance_meters(latitude, longitude, c[2], c[3])
    )
    distance = haversine_distance_meters(latitude, longitude, lat, lng)
    return distance, {"name": name, "type": loc_type}


async def remote_checkin(
    db: AsyncSession,
    employee_id: str,
    latitude: float,
    longitude: float,
    accuracy: float | None,
    photo: UploadFile,
    now: datetime | None = None,
) -> dict:
    now = now or datetime.now(timezone.utc)

    employee = await db.get(Employee, employee_id)
    if not employee.allow_remote:
        raise AppError(403, "REMOTE_NOT_ALLOWED", "Tài khoản này không được phép chấm công remote")

    photo_url = await upload_service.validate_and_save_image(photo, f"attendance-selfies/{uuid.uuid4()}.jpg", "JPEG")

    company = (await db.execute(select(Company).limit(1))).scalar_one()
    radius = company.gps_radius_meters
    distance, matched_location = await find_nearest_location(db, latitude, longitude)
    in_range = distance <= radius

    shift = await db.get(Shift, employee.shift_id)
    today = now.astimezone(VN_TZ).date()

    record = await _find_attendance_record(db, employee.id, shift.id, today)
    if record is None and shift.is_overnight:
        prev_day = today - timedelta(days=1)
        prev_record = await _find_attendance_record(db, employee.id, shift.id, prev_day)
        if prev_record is not None:
            record = prev_record
            today = prev_day

    is_new = record is None
    if is_new:
        record = AttendanceRecord(
            id=uuid.uuid4(), employee_id=employee.id, shift_id=shift.id, date=today,
            check_in_time=now, type="remote", status=calculate_status(now, None, today, shift),
            check_in_lat=latitude, check_in_lng=longitude, check_in_accuracy=accuracy,
            check_in_photo_url=photo_url,
            review_status="approved" if in_range else "pending",
            created_at=now, updated_at=now,
        )
        db.add(record)
        action = "check_in"
    elif record.check_out_time is None:
        record.check_out_time = now
        record.status = calculate_status(record.check_in_time, record.check_out_time, record.date, shift)
        if record.type == "remote":
            record.check_out_lat = latitude
            record.check_out_lng = longitude
            record.check_out_accuracy = accuracy
            record.check_out_photo_url = photo_url
            # A HR rejection is a deliberate human decision -- checkout re-evaluation only ever
            # toggles between approved/pending, never overrides an existing 'rejected'.
            if record.review_status != "rejected":
                record.review_status = "approved" if (record.review_status == "approved" and in_range) else "pending"
        record.updated_at = now
        action = "check_out"
    else:
        raise AppError(409, "ALREADY_CHECKED_OUT", "Đã check-out trong ca hôm nay")

    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        if not is_new:
            raise
        existing = await _find_attendance_record(db, employee.id, shift.id, today)
        existing.check_out_time = now
        existing.status = calculate_status(existing.check_in_time, existing.check_out_time, existing.date, shift)
        if existing.type == "remote":
            existing.check_out_lat = latitude
            existing.check_out_lng = longitude
            existing.check_out_accuracy = accuracy
            existing.check_out_photo_url = photo_url
            if existing.review_status != "rejected":
                existing.review_status = "approved" if (existing.review_status == "approved" and in_range) else "pending"
        existing.updated_at = now
        record = existing
        action = "check_out"

    await db.commit()
    await db.refresh(record)
    return {
        "id": str(record.id),
        "status": record.status,
        "action": action,
        "check_in_time": record.check_in_time.isoformat() if record.check_in_time else None,
        "check_out_time": record.check_out_time.isoformat() if record.check_out_time else None,
        "distance_meters": round(distance) if distance != float("inf") else None,
        "matched_location": matched_location if in_range else None,
        "review_status": record.review_status,
    }

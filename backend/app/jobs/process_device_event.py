import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.sync_session import SyncSessionLocal
from app.models.attendance_record import AttendanceRecord
from app.models.device_event import DeviceEvent
from app.models.employee import Employee
from app.models.shift import Shift
from app.services.attendance_service import calculate_status

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _find_record(db, employee_id, shift_id, record_date):
    return db.execute(
        select(AttendanceRecord).where(
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.shift_id == shift_id,
            AttendanceRecord.date == record_date,
        )
    ).scalar_one_or_none()


def _apply_event_to_record(record, event) -> None:
    if event.event_type == "checkin" and record.check_in_time is None:
        record.check_in_time = event.event_time
    elif event.event_type == "checkout":
        record.check_out_time = event.event_time
    record.status = calculate_status(record.check_in_time, record.check_out_time, record.date, record._shift)
    record.updated_at = datetime.now(timezone.utc)


def process_device_event(event_id: str, session_factory=None) -> None:
    session_factory = session_factory or SyncSessionLocal
    with session_factory() as db:
        event = db.get(DeviceEvent, event_id)
        if event is None or event.processed:
            return

        employee = db.execute(
            select(Employee).where(Employee.device_user_id == event.device_user_id, Employee.is_active == True)  # noqa: E712
        ).scalar_one_or_none()

        if employee is None or employee.shift_id is None:
            event.processed = True
            event.error = f"Unknown device_user_id: {event.device_user_id}"
            event.processed_at = datetime.now(timezone.utc)
            db.commit()
            return

        shift = db.get(Shift, employee.shift_id)

        if event.event_type not in ("checkin", "checkout"):
            event.processed = True
            event.error = f"Unsupported event_type for attendance: {event.event_type}"
            event.processed_at = datetime.now(timezone.utc)
            db.commit()
            return

        event_date = event.event_time.astimezone(VN_TZ).date()
        record = _find_record(db, employee.id, shift.id, event_date)

        if record is None and event.event_type == "checkout" and shift.is_overnight:
            prev_date = event_date - timedelta(days=1)
            prev_record = _find_record(db, employee.id, shift.id, prev_date)
            if prev_record is not None:
                record = prev_record
                event_date = prev_date

        is_new = record is None
        if is_new:
            record = AttendanceRecord(
                id=uuid.uuid4(),
                employee_id=employee.id,
                shift_id=shift.id,
                date=event_date,
                type="onsite",
                status="absent",
                source_event_id=event.id,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            db.add(record)

        record._shift = shift  # scratch attribute, not persisted — lets _apply_event_to_record reach tolerance/start_time
        _apply_event_to_record(record, event)

        event.processed = True
        event.processed_at = datetime.now(timezone.utc)

        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if not is_new:
                raise
            # Race: a concurrent worker created this (employee_id, shift_id, date) row between our
            # SELECT and INSERT. Re-fetch it and apply the event as an update instead of a duplicate insert.
            existing = _find_record(db, employee.id, shift.id, event_date)
            existing._shift = shift
            _apply_event_to_record(existing, event)
            event.processed = True
            event.processed_at = datetime.now(timezone.utc)
            db.commit()

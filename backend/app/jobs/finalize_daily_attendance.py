import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.sync_session import SyncSessionLocal
from app.models.attendance_record import AttendanceRecord
from app.models.employee import Employee
from app.models.shift import Shift

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def finalize_daily_attendance(session_factory=None, today: date | None = None) -> None:
    session_factory = session_factory or SyncSessionLocal
    today = today or datetime.now(VN_TZ).date()
    yesterday = today - timedelta(days=1)

    with session_factory() as db:
        employees = db.execute(
            select(Employee).where(Employee.is_active == True, Employee.shift_id.is_not(None))  # noqa: E712
        ).scalars().all()
        if not employees:
            return

        shift_ids = {e.shift_id for e in employees}
        shifts = db.execute(select(Shift).where(Shift.id.in_(shift_ids))).scalars().all()
        shift_by_id = {s.id: s for s in shifts}

        existing_pairs = {
            (row[0], row[1])
            for row in db.execute(
                select(AttendanceRecord.employee_id, AttendanceRecord.date).where(
                    AttendanceRecord.date.in_([today, yesterday])
                )
            ).all()
        }

        now = datetime.now(timezone.utc)
        for emp in employees:
            shift = shift_by_id.get(emp.shift_id)
            if shift is None:
                continue
            # Overnight shifts (e.g. 20:00->08:00) are still in progress at 23:59 on the
            # day they start, so evaluating `today` would wrongly mark them absent before
            # the shift has even ended. Evaluate `yesterday` instead — the day the shift
            # most recently started, which has definitely ended by now (~08:00 today).
            target_date = yesterday if shift.is_overnight else today
            if target_date.isoweekday() not in shift.working_days:
                continue
            if (emp.id, target_date) in existing_pairs:
                continue  # a record exists — incomplete stays incomplete via calculate_status, nothing to update
            try:
                with db.begin_nested():
                    db.add(
                        AttendanceRecord(
                            id=uuid.uuid4(), employee_id=emp.id, shift_id=shift.id, date=target_date,
                            status="absent", type="onsite", created_at=now, updated_at=now,
                        )
                    )
                    db.flush()
            except IntegrityError:
                continue  # a concurrent check-in created this record between our read and insert — leave it alone
        db.commit()

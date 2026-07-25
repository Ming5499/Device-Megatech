"""Seed realistic sample data (departments, office, shifts, employees, devices,
today's attendance) matching docs/FUWA Design System/ui_kits/attendance/data.js
so the local dev UI has something to look at. Local/dev only -- not for production.

Run: cd backend && .venv312/Scripts/python.exe -m app.scripts.seed_sample_data
"""
import asyncio
import secrets
import unicodedata
import uuid
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select

from app.core.security import hash_password
from app.db.base import async_session_factory
from app.models.attendance_record import AttendanceRecord
from app.models.department import Department
from app.models.device import Device
from app.models.employee import Employee
from app.models.office import Office
from app.models.shift import Shift

VN_OFFSET = timedelta(hours=7)
WORKDAYS = [1, 2, 3, 4, 5]

DEPARTMENTS = ["Ban giám đốc", "Kinh doanh", "Công nghệ", "Marketing", "Nhân sự"]

SHIFTS = [
    {"name": "Ca hành chính", "start": time(8, 30), "end": time(18, 30), "overnight": False, "default": True},
    {"name": "Ca sáng", "start": time(8, 30), "end": time(12, 0), "overnight": False, "default": False},
    {"name": "Ca chiều", "start": time(13, 30), "end": time(18, 30), "overnight": False, "default": False},
    {"name": "Ca tối", "start": time(20, 0), "end": time(8, 0), "overnight": True, "default": False},
]

EMPLOYEES = [
    {"name": "Hoàng Nguyên", "dept": "Ban giám đốc", "shift": "Ca hành chính", "title": "Giám đốc điều hành",
     "role": "DIRECTOR", "remote": True, "device_user_id": "001", "checkin": "08:20", "status": "on_time"},
    {"name": "Trần Thị Hương", "dept": "Nhân sự", "shift": "Ca hành chính", "title": "Trưởng phòng Nhân sự",
     "role": "HR", "remote": False, "device_user_id": "002", "checkin": "08:32", "status": "late"},
    {"name": "Lê Minh Cường", "dept": "Kinh doanh", "shift": "Ca sáng", "title": "Trưởng nhóm Sales",
     "role": "EMPLOYEE", "remote": False, "device_user_id": "003", "checkin": "08:31", "status": "on_time"},
    {"name": "Lý Thị Kim", "dept": "Kinh doanh", "shift": "Ca chiều", "title": "Chuyên viên CSKH",
     "role": "EMPLOYEE", "remote": False, "device_user_id": "004", "checkin": "13:35", "status": "late"},
    {"name": "Vũ Thị Phương", "dept": "Công nghệ", "shift": "Ca hành chính", "title": "Frontend Developer",
     "role": "EMPLOYEE", "remote": False, "device_user_id": "005", "checkin": "08:41", "status": "late"},
    {"name": "Đặng Quốc Giang", "dept": "Công nghệ", "shift": "Ca tối", "title": "DevOps Engineer",
     "role": "EMPLOYEE", "remote": False, "device_user_id": "006", "checkin": "20:05", "status": "on_time"},
    {"name": "Phạm Thu Dung", "dept": "Marketing", "shift": "Ca hành chính", "title": "Chuyên viên Marketing",
     "role": "EMPLOYEE", "remote": False, "device_user_id": "007", "checkin": None, "status": None},
]

DEVICES = [
    {"name": "ZKT-Main", "serial_number": "SN-ZKT-MAIN-001", "ip_address": "192.168.1.20", "port": 4370,
     "firmware_version": "2.3.1", "online": True},
    {"name": "ZKT-Gate", "serial_number": "SN-ZKT-GATE-002", "ip_address": "192.168.1.21", "port": 4370,
     "firmware_version": "2.1.0", "online": False},
    {"name": "SenseFace-01", "serial_number": "SN-SENSEFACE-003", "ip_address": "192.168.1.22", "port": 8000,
     "firmware_version": "3.0.2", "online": True},
]


def email_for(full_name: str) -> str:
    last_word = full_name.split()[-1].replace("Đ", "D").replace("đ", "d")
    normalized = unicodedata.normalize("NFKD", last_word)
    slug = "".join(c for c in normalized if not unicodedata.combining(c)).lower()
    return f"{slug}@fuwa.com.vn"


async def main() -> None:
    async with async_session_factory() as db:
        existing = (await db.execute(select(Department).limit(1))).scalar_one_or_none()
        if existing is not None:
            print("Sample data already present (found an existing department) -- aborting, nothing changed.")
            return

        now = datetime.now(timezone.utc)

        dept_by_name = {}
        for name in DEPARTMENTS:
            dept = Department(id=uuid.uuid4(), name=name, is_active=True, created_at=now, updated_at=now)
            db.add(dept)
            dept_by_name[name] = dept

        office = Office(
            id=uuid.uuid4(), name="Trụ sở chính", address="123 Nguyễn Văn Linh, Đà Nẵng",
            latitude=16.0678, longitude=108.2208, gps_radius_meters=200,
            is_active=True, created_at=now, updated_at=now,
        )
        db.add(office)

        shift_by_name = {}
        for s in SHIFTS:
            shift = Shift(
                id=uuid.uuid4(), name=s["name"], start_time=s["start"], end_time=s["end"],
                tolerance_minutes=15, working_days=WORKDAYS, is_overnight=s["overnight"],
                is_default=s["default"], is_active=True, created_at=now, updated_at=now,
            )
            db.add(shift)
            shift_by_name[s["name"]] = shift

        await db.flush()

        employees = []
        for i, e in enumerate(EMPLOYEES):
            emp = Employee(
                id=uuid.uuid4(),
                department_id=dept_by_name[e["dept"]].id,
                office_id=office.id,
                shift_id=shift_by_name[e["shift"]].id,
                full_name=e["name"],
                email=email_for(e["name"]),
                password_hash=hash_password("Test1234"),
                role=e["role"],
                job_title=e["title"],
                device_user_id=e["device_user_id"],
                allow_remote=e["remote"],
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            db.add(emp)
            employees.append((emp, e))

        for d in DEVICES:
            device = Device(
                id=uuid.uuid4(), office_id=office.id, name=d["name"], serial_number=d["serial_number"],
                device_token=secrets.token_hex(16), ip_address=d["ip_address"], port=d["port"],
                firmware_version=d["firmware_version"], last_attlog_stamp=0,
                last_online_at=now if d["online"] else None,
                is_active=True, created_at=now, updated_at=now,
            )
            db.add(device)

        await db.flush()

        today = date.today()
        for emp, e in employees:
            if e["checkin"] is None:
                continue  # left absent, so the daily/dashboard views show real absence synthesis
            hh, mm = (int(x) for x in e["checkin"].split(":"))
            check_in_local = datetime.combine(today, time(hh, mm))
            check_in_utc = (check_in_local - VN_OFFSET).replace(tzinfo=timezone.utc)
            record = AttendanceRecord(
                id=uuid.uuid4(), employee_id=emp.id, shift_id=emp.shift_id, date=today,
                check_in_time=check_in_utc, check_out_time=None, status=e["status"], type="onsite",
                created_at=now, updated_at=now,
            )
            db.add(record)

        await db.commit()
        print(f"Seeded: {len(DEPARTMENTS)} departments, 1 office, {len(SHIFTS)} shifts, "
              f"{len(EMPLOYEES)} employees, {len(DEVICES)} devices, "
              f"{sum(1 for _, e in employees if e['checkin'])} attendance records for today.")
        print("All employee passwords: Test1234")
        for emp, e in employees:
            print(f"  {e['role']:9s} {emp.email}")


if __name__ == "__main__":
    asyncio.run(main())

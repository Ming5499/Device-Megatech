from datetime import date, datetime

from pydantic import BaseModel


class AttendanceEditRequest(BaseModel):
    check_in_time: datetime | None = None
    check_out_time: datetime | None = None
    note: str | None = None


class AttendanceManualCreate(BaseModel):
    employee_id: str
    shift_id: str
    date: date
    check_in_time: datetime | None = None
    check_out_time: datetime | None = None
    note: str | None = None

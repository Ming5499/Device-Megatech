from datetime import date

from pydantic import BaseModel


class LeaveRequestCreate(BaseModel):
    employee_id: str | None = None
    leave_type_id: str
    date_from: date
    date_to: date
    half_day: str | None = None
    reason: str | None = None


class LeaveRequestReview(BaseModel):
    status: str

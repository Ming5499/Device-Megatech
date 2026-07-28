from datetime import date

from pydantic import BaseModel


class LeaveAllocationCreate(BaseModel):
    employee_ids: list[str]
    leave_type_id: str
    days_granted: float
    valid_from: date
    valid_to: date
    note: str | None = None

from pydantic import BaseModel


class DashboardStats(BaseModel):
    total_employees: int
    on_time: int
    late: int
    remote: int
    absent: int


class RecentCheckin(BaseModel):
    employee_id: str
    full_name: str
    department: str | None
    check_in_time: str
    status: str
    type: str


class ShiftToday(BaseModel):
    name: str
    start: str
    end: str
    count: int


class DepartmentCount(BaseModel):
    department: str
    count: int


class DashboardSummaryOut(BaseModel):
    date: str
    stats: DashboardStats
    recent_checkins: list[RecentCheckin]
    shifts_today: list[ShiftToday]
    by_department: list[DepartmentCount]

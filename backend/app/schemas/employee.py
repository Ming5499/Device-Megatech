from pydantic import BaseModel


class RefOut(BaseModel):
    id: str
    name: str


class EmployeeOut(BaseModel):
    id: str
    full_name: str
    email: str
    role: str
    job_title: str | None
    department: RefOut | None
    office: RefOut | None
    shift: RefOut | None
    device_user_id: str | None
    allow_remote: bool
    is_active: bool


class EmployeeCreate(BaseModel):
    full_name: str
    email: str
    password: str
    role: str
    job_title: str | None = None
    department_id: str | None = None
    office_id: str | None = None
    shift_id: str | None = None
    device_user_id: str | None = None
    allow_remote: bool = False

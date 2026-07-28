from typing import Literal

from pydantic import BaseModel, EmailStr

EmployeeRole = Literal["DIRECTOR", "HR", "EMPLOYEE", "GUARD"]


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
    photo_url: str | None
    allow_remote: bool
    is_active: bool


class EmployeeCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    role: EmployeeRole
    job_title: str | None = None
    department_id: str | None = None
    office_id: str | None = None
    shift_id: str | None = None
    device_user_id: str | None = None
    allow_remote: bool = False


class EmployeeUpdate(BaseModel):
    full_name: str | None = None
    job_title: str | None = None
    department_id: str | None = None
    office_id: str | None = None
    shift_id: str | None = None
    device_user_id: str | None = None
    allow_remote: bool | None = None
    attention_note: str | None = None


class BiometricEnrollmentRequest(BaseModel):
    device_id: str
    biometric_type: Literal["fingerprint", "face"]


class DeviceRemovalRequest(BaseModel):
    device_id: str

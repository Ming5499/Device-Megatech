from pydantic import BaseModel

from app.schemas.employee import RefOut


class DepartmentCreate(BaseModel):
    name: str


class DepartmentUpdate(BaseModel):
    name: str | None = None
    manager_id: str | None = None
    is_active: bool | None = None


class DepartmentOut(BaseModel):
    id: str
    name: str
    manager: RefOut | None
    employee_count: int
    is_active: bool

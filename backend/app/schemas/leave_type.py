from pydantic import BaseModel


class LeaveTypeCreate(BaseModel):
    name: str
    color: str
    requires_allocation: bool = True


class LeaveTypeUpdate(BaseModel):
    name: str | None = None
    color: str | None = None
    requires_allocation: bool | None = None
    is_active: bool | None = None

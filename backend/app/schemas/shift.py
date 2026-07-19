from pydantic import BaseModel


class ShiftCreate(BaseModel):
    name: str
    start_time: str  # "HH:MM"
    end_time: str
    tolerance_minutes: int = 10
    working_days: list[int] = [1, 2, 3, 4, 5]
    is_overnight: bool = False
    is_default: bool = False


class ShiftUpdate(BaseModel):
    name: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    tolerance_minutes: int | None = None
    working_days: list[int] | None = None
    is_overnight: bool | None = None
    is_default: bool | None = None
    is_active: bool | None = None


class ShiftOut(BaseModel):
    id: str
    name: str
    start_time: str
    end_time: str
    tolerance_minutes: int
    working_days: list[int]
    is_overnight: bool
    is_default: bool
    is_active: bool

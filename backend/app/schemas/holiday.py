from datetime import date

from pydantic import BaseModel


class HolidayCreate(BaseModel):
    name: str
    date_from: date
    date_to: date


class HolidayUpdate(BaseModel):
    name: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    is_active: bool | None = None

from datetime import date, datetime

from pydantic import BaseModel, field_validator


class AttendanceEditRequest(BaseModel):
    check_in_time: datetime | None = None
    check_out_time: datetime | None = None
    note: str | None = None

    @field_validator("check_in_time", "check_out_time")
    @classmethod
    def require_timezone_aware(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return value
        if value.tzinfo is None:
            raise ValueError("Datetime phải có timezone thông tin (tzinfo)")
        return value


class AttendanceManualCreate(BaseModel):
    employee_id: str
    shift_id: str
    date: date
    check_in_time: datetime | None = None
    check_out_time: datetime | None = None
    note: str | None = None

    @field_validator("check_in_time", "check_out_time")
    @classmethod
    def require_timezone_aware(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return value
        if value.tzinfo is None:
            raise ValueError("Datetime phải có timezone thông tin (tzinfo)")
        return value


class RemoteCheckinRequest(BaseModel):
    latitude: float
    longitude: float
    accuracy: float | None = None

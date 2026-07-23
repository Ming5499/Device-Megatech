from pydantic import BaseModel


class SettingsOut(BaseModel):
    company_name: str
    address: str | None
    timezone: str
    gps_radius_meters: int
    default_start_time: str
    default_end_time: str
    default_tolerance_minutes: int
    default_work_days: list[int]
    logo_url: str | None


class SettingsUpdate(BaseModel):
    company_name: str | None = None
    address: str | None = None
    gps_radius_meters: int | None = None
    default_start_time: str | None = None
    default_end_time: str | None = None
    default_tolerance_minutes: int | None = None
    default_work_days: list[int] | None = None

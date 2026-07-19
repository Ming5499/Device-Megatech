from pydantic import BaseModel


class OfficeCreate(BaseModel):
    name: str
    address: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    gps_radius_meters: int | None = None


class OfficeUpdate(BaseModel):
    name: str | None = None
    address: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    gps_radius_meters: int | None = None
    is_active: bool | None = None


class OfficeOut(BaseModel):
    id: str
    name: str
    address: str | None
    latitude: float | None
    longitude: float | None
    gps_radius_meters: int | None
    is_active: bool

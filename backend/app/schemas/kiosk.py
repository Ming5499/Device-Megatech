from pydantic import BaseModel


class KioskTokenCreate(BaseModel):
    device_id: str
    office_id: str | None = None


class VisitorLogCreate(BaseModel):
    visitor_name: str
    id_number: str | None = None
    vehicle_plate: str | None = None
    purpose: str | None = None

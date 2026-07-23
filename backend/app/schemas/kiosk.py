from pydantic import BaseModel


class KioskTokenCreate(BaseModel):
    device_id: str
    office_id: str | None = None

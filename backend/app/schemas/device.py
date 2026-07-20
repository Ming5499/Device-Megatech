from pydantic import BaseModel

from app.schemas.employee import RefOut


class DeviceCreate(BaseModel):
    name: str
    serial_number: str
    office_id: str | None = None
    ip_address: str | None = None
    port: int = 4370


class DeviceOut(BaseModel):
    id: str
    name: str
    serial_number: str
    ip_address: str | None
    port: int
    office: RefOut | None
    last_online_at: str | None
    status: str
    firmware_version: str | None


class DeviceCreateOut(BaseModel):
    id: str
    device_token: str
    setup_instructions: str

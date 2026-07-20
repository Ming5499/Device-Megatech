import ipaddress

from pydantic import BaseModel, Field, field_validator

from app.schemas.employee import RefOut


class DeviceCreate(BaseModel):
    name: str
    serial_number: str
    office_id: str | None = None
    ip_address: str | None = None
    port: int = Field(default=4370, ge=1, le=65535)

    @field_validator("ip_address")
    @classmethod
    def reject_non_device_addresses(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            ip = ipaddress.ip_address(value)
        except ValueError:
            raise ValueError("ip_address không hợp lệ")
        # Real ZKTeco devices sit on a private LAN (10/8, 172.16/12, 192.168/16) — that's
        # the expected, required case for this on-premise product, so it stays allowed.
        # Loopback/link-local/multicast/unspecified can never be a real device and would
        # let ping_device() probe the server's own local services (SSRF-adjacent).
        if ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified or ip.is_reserved:
            raise ValueError("ip_address không được là loopback/link-local/multicast")
        return value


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

import ipaddress

from pydantic import BaseModel, Field, field_validator

from app.schemas.employee import RefOut

# "This network" (RFC 791/1122) -- 0.0.0.0/8 minus the single address 0.0.0.0 is covered
# by neither is_unspecified (only the exact 0.0.0.0) nor is_reserved (240.0.0.0/4 only
# for IPv4), so it needs an explicit check alongside the five ipaddress properties below.
_THIS_NETWORK_V4 = ipaddress.ip_network("0.0.0.0/8")


def _is_device_address(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified or ip.is_reserved:
        return False
    if ip.version == 4 and ip in _THIS_NETWORK_V4:
        return False
    return True


def _validate_ip_address(value: str | None) -> str | None:
    if value is None:
        return value
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        raise ValueError("ip_address không hợp lệ")
    # Real ZKTeco devices sit on a private LAN (10/8, 172.16/12, 192.168/16) — that's
    # the expected, required case for this on-premise product, so it stays allowed.
    # Loopback/link-local/multicast/unspecified/this-network can never be a real
    # device and would let ping_device() probe the server's own local services
    # (SSRF-adjacent).
    if not _is_device_address(ip):
        raise ValueError("ip_address không được là loopback/link-local/multicast")
    return value


class DeviceCreate(BaseModel):
    name: str
    serial_number: str
    office_id: str | None = None
    ip_address: str | None = None
    port: int = Field(default=4370, ge=1, le=65535)
    comm_key: int = Field(default=0, ge=0, le=999999)

    @field_validator("ip_address")
    @classmethod
    def reject_non_device_addresses(cls, value: str | None) -> str | None:
        return _validate_ip_address(value)


class DeviceUpdate(BaseModel):
    name: str | None = None
    office_id: str | None = None
    ip_address: str | None = None
    port: int | None = Field(default=None, ge=1, le=65535)
    comm_key: int | None = Field(default=None, ge=0, le=999999)

    @field_validator("ip_address")
    @classmethod
    def reject_non_device_addresses(cls, value: str | None) -> str | None:
        return _validate_ip_address(value)


class DeviceOut(BaseModel):
    id: str
    name: str
    serial_number: str
    ip_address: str | None
    port: int
    comm_key: int
    office: RefOut | None
    last_online_at: str | None
    status: str
    firmware_version: str | None


class DeviceCreateOut(BaseModel):
    id: str
    device_token: str
    setup_instructions: str


class DeviceEventOut(BaseModel):
    id: str
    device_user_id: str
    employee_name: str | None
    event_type: str
    event_time: str
    verify_mode: str | None
    processed: bool

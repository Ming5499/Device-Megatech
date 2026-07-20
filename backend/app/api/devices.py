from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.device import DeviceCreate
from app.services import device_service

router = APIRouter(prefix="/api/devices", tags=["devices"])


@router.get("")
async def list_devices(
    is_active: bool = True,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    rows = await device_service.list_devices(db, is_active=is_active)
    return success_response([await device_service.to_device_out(db, r) for r in rows])


@router.post("")
async def create_device(
    payload: DeviceCreate,
    current: dict = Depends(require_role("DIRECTOR")),
    db: AsyncSession = Depends(get_db),
):
    device = await device_service.create_device(
        db, payload.name, payload.serial_number, payload.office_id, payload.ip_address, payload.port
    )
    return success_response(
        {
            "id": str(device.id),
            "device_token": device.device_token,
            "setup_instructions": f"Cấu hình ADMS: Server=<domain>, Port=80, Token={device.device_token}",
        }
    )

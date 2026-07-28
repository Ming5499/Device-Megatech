from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.deps import get_db
from app.schemas.common import success_response
from app.schemas.device import DeviceCreate, DeviceUpdate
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
        db, payload.name, payload.serial_number, payload.office_id, payload.ip_address, payload.port,
        payload.comm_key,
    )
    return success_response(
        {
            "id": str(device.id),
            "device_token": device.device_token,
            "setup_instructions": f"Cấu hình ADMS: Server=<domain>, Port=80, Token={device.device_token}",
        }
    )


@router.patch("/{device_id}")
async def update_device(
    device_id: str,
    payload: DeviceUpdate,
    current: dict = Depends(require_role("DIRECTOR")),
    db: AsyncSession = Depends(get_db),
):
    device = await device_service.update_device(db, device_id, **payload.model_dump(exclude_unset=True))
    return success_response(await device_service.to_device_out(db, device))


@router.post("/{device_id}/ping")
async def ping_device(
    device_id: str,
    response: Response,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    device = await device_service.get_device_or_404(db, device_id)
    reachable, latency_ms = await device_service.ping_device(device)
    if not reachable:
        response.status_code = 503
    return success_response({"reachable": reachable, "latency_ms": latency_ms})


@router.post("/{device_id}/sync-time")
async def sync_time(
    device_id: str,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    await device_service.get_device_or_404(db, device_id)
    cmd = await device_service.sync_device_time(db, device_id)
    return success_response({"command_id": cmd.id, "server_time": datetime.now(timezone.utc).isoformat()})


@router.post("/{device_id}/sync-users")
async def sync_users(
    device_id: str,
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    await device_service.get_device_or_404(db, device_id)
    count = await device_service.sync_all_users_to_device(db, device_id)
    return success_response({"queued_commands": count, "message": f"{count} lệnh đồng bộ đã được xếp vào queue"})


@router.get("/{device_id}/events")
async def list_device_events(
    device_id: str,
    processed: bool | None = None,
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=200),
    current: dict = Depends(require_role("DIRECTOR", "HR")),
    db: AsyncSession = Depends(get_db),
):
    await device_service.get_device_or_404(db, device_id)
    rows = await device_service.list_device_events(
        db, device_id, processed=processed, from_date=from_date, to_date=to_date, page=page, per_page=per_page
    )
    return success_response([await device_service.to_device_event_out(db, r) for r in rows])

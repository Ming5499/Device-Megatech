import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.config import settings
from app.models.device import Device
from app.models.kiosk_token import KioskToken


async def create_kiosk_token(db: AsyncSession, device_id: str, office_id: str | None, created_by: str) -> dict:
    device = await db.get(Device, device_id)
    if device is None:
        raise AppError(404, "NOT_FOUND", "Không tìm thấy thiết bị")

    resolved_office_id = office_id or (str(device.office_id) if device.office_id else None)
    token = str(uuid.uuid4())
    kiosk = KioskToken(
        id=uuid.uuid4(),
        token=token,
        device_id=device_id,
        office_id=resolved_office_id,
        created_by=created_by,
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    db.add(kiosk)
    await db.commit()

    base_url = settings.frontend_origin
    return {"kiosk_token": token, "setup_url": f"{base_url}/kiosk?t={token}"}


async def validate_and_touch_kiosk_token(db: AsyncSession, raw_token: str | None) -> KioskToken:
    if not raw_token:
        raise AppError(401, "INVALID_KIOSK_TOKEN", "Kiosk token không hợp lệ")

    kiosk = (
        await db.execute(select(KioskToken).where(KioskToken.token == raw_token))
    ).scalar_one_or_none()
    if kiosk is None or not kiosk.is_active:
        raise AppError(401, "INVALID_KIOSK_TOKEN", "Kiosk token không hợp lệ hoặc đã bị vô hiệu hóa")

    kiosk.last_used_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(kiosk)
    return kiosk

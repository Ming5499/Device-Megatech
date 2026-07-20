from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.models.device import Device

router = APIRouter(tags=["webhook"])


async def _get_device_by_serial(db: AsyncSession, sn: str) -> Device | None:
    result = await db.execute(select(Device).where(Device.serial_number == sn, Device.is_active == True))  # noqa: E712
    return result.scalar_one_or_none()


@router.get("/iclock/cdata")
async def device_handshake(SN: str, db: AsyncSession = Depends(get_db)):
    device = await _get_device_by_serial(db, SN)
    if device is None:
        raise HTTPException(status_code=401, detail="Unknown device")

    device.last_online_at = datetime.now(timezone.utc)
    await db.commit()

    response_text = (
        f"GET OPTION FROM: {SN}\n"
        f"ATTLOGStamp={device.last_attlog_stamp}\n"
        f"OPERLOGStamp=9999\n"
        f"ATTPHOTOStamp=0\n"
        f"ErrorDelay=30\n"
        f"Delay=10\n"
        f"TransTimes=00:00;14:05\n"
        f"TransInterval=1\n"
        f"TransFlag=TransData AttLog\n"
        f"TimeZone=7\n"
        f"Realtime=1\n"
        f"Encrypt=None\n"
    )
    return PlainTextResponse(response_text)

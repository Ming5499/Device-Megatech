import logging
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.deps import get_db
from app.jobs.process_device_event import process_device_event
from app.jobs.queue import get_queue
from app.models.device import Device
from app.models.device_command import DeviceCommand
from app.models.device_event import DeviceEvent
from app.models.employee import Employee

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")

router = APIRouter(tags=["webhook"])
logger = logging.getLogger(__name__)


async def _get_device_by_serial(db: AsyncSession, sn: str) -> Device | None:
    result = await db.execute(select(Device).where(Device.serial_number == sn, Device.is_active == True))  # noqa: E712
    return result.scalar_one_or_none()


async def _handle_biometric_enrollment_push(db: AsyncSession, device: Device, table: str, body: str) -> PlainTextResponse:
    """Máy đẩy về khi 1 NV hoàn tất đăng ký vân tay/khuôn mặt tại máy.

    Định dạng dòng chưa verify trên phần cứng thật (xem docs/decisions.md) --
    chỉ tin cậy field đầu tiên (PIN) để giảm rủi ro parse sai nếu định dạng
    thực tế khác quy ước tài liệu đã tham khảo. Không lưu phần dữ liệu
    template còn lại trong dòng.
    """
    field = "fingerprint_enrolled_at" if table == "FP" else "face_enrolled_at"
    now = datetime.now(timezone.utc)
    updated = 0
    for line in body.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        pin = line.split("\t")[0].strip()
        if not pin:
            continue
        result = await db.execute(
            select(Employee).where(Employee.device_user_id == pin, Employee.is_active == True)  # noqa: E712
        )
        employee = result.scalar_one_or_none()
        if employee is not None:
            setattr(employee, field, now)
            updated += 1

    device.last_online_at = now
    await db.commit()
    return PlainTextResponse(f"OK: {updated}")


VERIFY_MODE_MAP = {"0": "password", "1": "fingerprint", "3": "card", "15": "face"}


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
        f"TransFlag=TransData AttLog EnrollFP FACE\n"
        f"TimeZone=7\n"
        f"Realtime=1\n"
        f"Encrypt=None\n"
    )
    return PlainTextResponse(response_text)


@router.post("/iclock/cdata")
async def receive_attlog(
    SN: str,
    table: str = "ATTLOG",
    Stamp: int = 0,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
):
    device = await _get_device_by_serial(db, SN)
    if device is None:
        return PlainTextResponse("ERROR")

    body = (await request.body()).decode("utf-8", errors="replace")

    # TEMP DIAGNOSTIC (2026-07-29): real SenseFace 4A pushed table=BIODATA after an
    # enroll attempt, not "FP"/"FACE" as DEV-09 originally assumed -- log a bounded
    # PREFIX only (not the full body) so the field/delimiter structure can be
    # confirmed without persisting a full biometric template in plaintext logs
    # (BIODATA's payload is expected to contain the actual fingerprint template).
    # Remove this once table=BIODATA is properly handled. See docs/decisions.md.
    if table not in ("ATTLOG", "FP", "FACE"):
        # .warning (not .info): root logger defaults to WARNING, no logging.basicConfig
        # anywhere in this app -- .info would silently never appear in `docker logs`.
        logger.warning(
            "Unrecognized table=%s pushed by SN=%s, Stamp=%s, body_length=%d, prefix: %r",
            table, SN, Stamp, len(body), body[:120],
        )

    if table in ("FP", "FACE"):
        return await _handle_biometric_enrollment_push(db, device, table, body)

    lines = body.strip().split("\n")

    created_event_ids: list[uuid.UUID] = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith("ATTLOG"):
            continue
        parts = line.split("\t")
        if len(parts) < 4:
            continue
        user_id, dt_str, status, verify = parts[0], parts[1], parts[2], parts[3]

        try:
            naive_dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        event_time_utc = naive_dt.replace(tzinfo=VN_TZ).astimezone(timezone.utc)

        event = DeviceEvent(
            id=uuid.uuid4(),
            device_id=device.id,
            device_user_id=user_id,
            event_type="checkin" if status == "0" else "checkout",
            event_time=event_time_utc,
            verify_mode=VERIFY_MODE_MAP.get(verify, "unknown"),
            raw_payload={"user_id": user_id, "datetime": dt_str, "status": status, "verify": verify},
            processed=False,
            created_at=datetime.now(timezone.utc),
        )
        db.add(event)
        created_event_ids.append(event.id)

    device.last_online_at = datetime.now(timezone.utc)
    await db.commit()

    # Enqueue only AFTER commit — the RQ worker runs in a separate process with its own DB
    # connection and would not see these rows if enqueued while still inside this transaction.
    queue = get_queue()
    for event_id in created_event_ids:
        queue.enqueue(process_device_event, str(event_id))

    return PlainTextResponse(f"OK: {len(created_event_ids)}")


@router.get("/iclock/getrequest")
async def heartbeat(SN: str, db: AsyncSession = Depends(get_db)):
    device = await _get_device_by_serial(db, SN)
    if device is None:
        # Per docs/HIS_ZKTeco_Fuwa_AMS_v1.0.md §3.4: unlike /iclock/cdata's handshake (which
        # 401s an unknown serial), an unrecognized heartbeat just gets "OK" -- there is no
        # config/auth handed out here for an attacker to learn from, and a device that was
        # deactivated after registering should quietly stop receiving commands, not get an
        # error response it has no handler for.
        return PlainTextResponse("OK")

    device.last_online_at = datetime.now(timezone.utc)

    pending_cmd = (
        await db.execute(
            select(DeviceCommand)
            .where(DeviceCommand.device_id == device.id, DeviceCommand.status == "pending")
            .order_by(DeviceCommand.created_at)
            .limit(1)
        )
    ).scalar_one_or_none()

    if pending_cmd is None:
        await db.commit()
        return PlainTextResponse("OK")

    pending_cmd.status = "sent"
    pending_cmd.sent_at = datetime.now(timezone.utc)
    await db.commit()

    return PlainTextResponse(f"C:{pending_cmd.id}:{pending_cmd.command_text}")


@router.post("/iclock/devicecmd")
async def command_result(SN: str, request: Request, db: AsyncSession = Depends(get_db)):
    device = await _get_device_by_serial(db, SN)
    body = (await request.body()).decode("utf-8", errors="replace")
    params = dict(p.split("=", 1) for p in body.split("&") if "=" in p)

    if device is not None:
        try:
            cmd_id = int(params.get("ID", -1))
            return_code = int(params.get("Return", -1))
        except ValueError:
            return PlainTextResponse("OK")

        cmd = await db.get(DeviceCommand, cmd_id)
        # A command can only be completed by the device it was actually queued for -- otherwise
        # any registered device could mark another device's commands done/error by guessing the
        # small sequential integer ID (device_commands.id is a plain SERIAL, per the ERD).
        if cmd is not None and cmd.device_id == device.id:
            cmd.status = "done" if return_code == 0 else "error"
            cmd.result_code = return_code
            cmd.completed_at = datetime.now(timezone.utc)
            await db.commit()

    return PlainTextResponse("OK")

import re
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

_PIN_RE = re.compile(r"Pin=(\S+)")
_TYPE_RE = re.compile(r"Type=(\d+)")


async def _get_device_by_serial(db: AsyncSession, sn: str) -> Device | None:
    result = await db.execute(select(Device).where(Device.serial_number == sn, Device.is_active == True))  # noqa: E712
    return result.scalar_one_or_none()


async def _handle_biometric_enrollment_push(db: AsyncSession, device: Device, table: str, body: str) -> PlainTextResponse:
    """Máy đẩy về khi 1 NV hoàn tất đăng ký vân tay tại máy.

    table=BIODATA đã XÁC NHẬN trên máy SenseFace 4A thật (2026-07-29, xem
    docs/decisions.md) -- mỗi dòng dạng:
        BIODATA Pin=<pin>\tNo=..\tIndex=..\tValid=<0|1>\tDuress=..\tType=<n>\t
        MajorVer=..\tMinorVer=..\tFormat=..\tTmp=<template, base64>
    PIN nằm trong field "Pin=" (không phải field đầu dòng trần như DEV-09 gốc
    giả định cho table=FP/FACE, chưa từng thấy trên máy thật) -- lấy qua regex
    thay vì split("\t")[0]. Chỉ set *_enrolled_at khi Valid=1 (máy tự đánh dấu
    template lỗi/không hợp lệ qua Valid=0, bỏ qua). Type=1 xác nhận là VÂN TAY
    (mẫu thật duy nhất có được) -- giá trị Type cho khuôn mặt CHƯA CÓ dữ liệu
    thật để xác nhận (hệ thống hiện không kích hoạt được enroll khuôn mặt qua
    web, xem zk_tcp_client.py), nên mọi Type khác 1 đều bị bỏ qua thay vì đoán
    field face_enrolled_at. Không lưu phần "Tmp=" (template thật) vào DB -- máy
    chấm công là nơi lưu trữ/đối chiếu duy nhất.

    table=FP/FACE (giả định cũ của DEV-09, chưa từng thấy xuất hiện thật) vẫn
    giữ lại làm fallback vô hại, phòng khi model/firmware khác dùng tên bảng đó.
    """
    now = datetime.now(timezone.utc)
    updated = 0
    for line in body.strip().split("\n"):
        line = line.strip()
        if not line:
            continue

        if table == "BIODATA":
            pin_match = _PIN_RE.search(line)
            if pin_match is None or "Valid=1" not in line:
                continue
            pin = pin_match.group(1)
            type_match = _TYPE_RE.search(line)
            if type_match is None or type_match.group(1) != "1":
                continue
            field = "fingerprint_enrolled_at"
        else:
            pin = line.split("\t")[0].strip()
            if not pin:
                continue
            field = "fingerprint_enrolled_at" if table == "FP" else "face_enrolled_at"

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

    if table in ("FP", "FACE", "BIODATA"):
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

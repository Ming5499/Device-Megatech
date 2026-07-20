from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.models.shift import Shift

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def calculate_status(
    check_in_time: datetime | None, check_out_time: datetime | None, record_date: date, shift: Shift
) -> str:
    if check_in_time is None:
        return "absent"
    if check_out_time is None:
        return "incomplete"

    shift_start_local = datetime.combine(record_date, shift.start_time, tzinfo=VN_TZ)
    deadline = shift_start_local + timedelta(minutes=shift.tolerance_minutes)

    return "on_time" if check_in_time <= deadline else "late"

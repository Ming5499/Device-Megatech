from io import BytesIO

from openpyxl import Workbook

_COLUMNS = [
    ("Họ tên", lambda r: r["employee"]["full_name"]),
    ("Phòng ban", lambda r: r["department"]),
    ("Ca", lambda r: r["shift"]),
    ("Đúng giờ", lambda r: r["on_time"]),
    ("Muộn", lambda r: r["late"]),
    ("Vắng", lambda r: r["absent"]),
    ("Chưa hoàn tất", lambda r: r["incomplete"]),
    ("Tổng công", lambda r: r["total_working_days"]),
]

_LEAVE_BALANCE_COLUMNS = [
    ("Họ tên", lambda r: r["employee"]["full_name"]),
    ("Loại ngày nghỉ", lambda r: r["leave_type"]["name"]),
    ("Đã phân bổ", lambda r: r["days_granted"]),
    ("Đã dùng", lambda r: r["days_used"]),
    ("Còn lại", lambda r: r["days_remaining"]),
]


def build_monthly_report_xlsx(report: dict) -> BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "Báo cáo chấm công"
    ws.append([label for label, _ in _COLUMNS])
    for record in report["records"]:
        ws.append([getter(record) for _, getter in _COLUMNS])

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


def build_leave_balance_xlsx(rows: list[dict]) -> BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "Phân bổ ngày nghỉ"
    ws.append([label for label, _ in _LEAVE_BALANCE_COLUMNS])
    for row in rows:
        ws.append([getter(row) for _, getter in _LEAVE_BALANCE_COLUMNS])
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer

from io import BytesIO

from openpyxl import Workbook

_FORMULA_TRIGGER_CHARS = ("=", "+", "-", "@", "\t", "\r")


def _sanitize_cell(value):
    """Neutralize CSV/Excel formula injection (CWE-1236).

    Spreadsheet apps treat a cell as a formula when it starts with one of
    the trigger characters below. User-controlled free-text fields (employee
    names, department/shift/leave-type names) must not be able to trigger
    formula evaluation when the export is opened in Excel/LibreOffice, so we
    prefix such values with a leading single-quote to force literal-text
    interpretation. Non-string values pass through unchanged.
    """
    if isinstance(value, str) and value.startswith(_FORMULA_TRIGGER_CHARS):
        return "'" + value
    return value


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
        ws.append([_sanitize_cell(getter(record)) for _, getter in _COLUMNS])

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
        ws.append([_sanitize_cell(getter(row)) for _, getter in _LEAVE_BALANCE_COLUMNS])
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer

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

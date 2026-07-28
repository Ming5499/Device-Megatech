from openpyxl import load_workbook

from app.services.report_export_service import (
    build_leave_balance_xlsx,
    build_monthly_report_xlsx,
)


def test_build_leave_balance_xlsx_sanitizes_formula_in_employee_name():
    rows = [
        {
            "employee": {"full_name": "=1+1"},
            "leave_type": {"name": "Nghỉ phép năm"},
            "days_granted": 12,
            "days_used": 2,
            "days_remaining": 10,
        },
    ]

    buffer = build_leave_balance_xlsx(rows)
    wb = load_workbook(buffer)
    ws = wb.active
    row = [c.value for c in ws[2]]

    assert row[0] == "'=1+1"


def test_build_leave_balance_xlsx_sanitizes_formula_in_leave_type_name():
    rows = [
        {
            "employee": {"full_name": "Nguyễn Văn A"},
            "leave_type": {"name": "=cmd|'/c calc'!A1"},
            "days_granted": 12,
            "days_used": 2,
            "days_remaining": 10,
        },
    ]

    buffer = build_leave_balance_xlsx(rows)
    wb = load_workbook(buffer)
    ws = wb.active
    row = [c.value for c in ws[2]]

    assert row[1] == "'=cmd|'/c calc'!A1"


def test_build_monthly_report_xlsx_sanitizes_formula_in_row_values():
    report = {
        "period": "01/07/2026 - 31/07/2026",
        "records": [
            {
                "employee": {"full_name": "=1+1"},
                "department": "+DDE(calc)",
                "shift": "@SUM(A1)",
                "on_time": 20,
                "late": 1,
                "absent": 0,
                "incomplete": 1,
                "total_working_days": 22,
            },
        ],
    }

    buffer = build_monthly_report_xlsx(report)
    wb = load_workbook(buffer)
    ws = wb.active
    row = [c.value for c in ws[2]]

    assert row[0] == "'=1+1"
    assert row[1] == "'+DDE(calc)"
    assert row[2] == "'@SUM(A1)"


def test_build_leave_balance_xlsx_leaves_normal_names_unchanged():
    rows = [
        {
            "employee": {"full_name": "Nguyễn Văn A"},
            "leave_type": {"name": "Nghỉ phép năm"},
            "days_granted": 12,
            "days_used": 2,
            "days_remaining": 10,
        },
    ]

    buffer = build_leave_balance_xlsx(rows)
    wb = load_workbook(buffer)
    ws = wb.active
    row = [c.value for c in ws[2]]

    assert row == ["Nguyễn Văn A", "Nghỉ phép năm", 12, 2, 10]

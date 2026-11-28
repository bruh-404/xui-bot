import os
from datetime import datetime, timezone
from io import BytesIO

import jdatetime
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from bot.db.models import SectionType
from bot.ui.formatters import bytes_to_gb_float


def format_jalali_for_excel(dt: datetime | None) -> str:

    if not dt:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    j_dt = jdatetime.datetime.fromgregorian(datetime=dt)
    return j_dt.strftime("%Y/%m/%d %H:%M")


def build_billing_excel(
    section: str,
    period_start: datetime,
    rows: list[dict],
    is_closed: bool = False,
    closed_at: datetime | None = None,
) -> tuple[bytes, str]:

    wb = Workbook()
    ws = wb.active
    ws.title = "صورتحساب" if section == SectionType.TUNNEL.value else "صورتحساب عادی"

    ws.views.sheetView[0].rightToLeft = True

    HEADER_FILL = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    HEADER_FONT = Font(name="Tahoma", size=11, bold=True, color="FFFFFF")
    TOTAL_FILL = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    TOTAL_FONT = Font(name="Tahoma", size=11, bold=True, color="0F172A")
    BODY_FONT = Font(name="Tahoma", size=10, color="000000")
    BORDER_THIN = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )
    BORDER_DOUBLE_BOTTOM = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="94A3B8"),
        bottom=Side(style="double", color="1E3A8A"),
    )

    ALIGN_CENTER = Alignment(horizontal="center", vertical="center")
    ALIGN_RIGHT = Alignment(horizontal="right", vertical="center")

    is_tunnel = section == SectionType.TUNNEL.value

    if is_tunnel:
        headers = [
            "نام کاربر",
            "حجم تنظیم‌شده (GB)",
            "حجم مصرفی (GB)",
            "زمان تنظیم‌شده (روز)",
            "زمان باقی‌مانده",
            "تعداد ریست حجم",
            "توضیحات",
        ]
        col_widths = [22, 20, 20, 20, 22, 18, 35]
    else:
        headers = [
            "نام کاربر",
            "حجم (GB)",
            "حجم مصرفی (GB)",
            "زمان (روز)",
            "زمان باقی‌مانده",
            "توضیحات",
        ]
        col_widths = [22, 20, 20, 20, 22, 35]

    ws.append(headers)
    ws.row_dimensions[1].height = 28

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = ALIGN_CENTER
        cell.border = BORDER_THIN

    ws.freeze_panes = "A2"

    current_row = 2
    for r in rows:
        allocated_gb = bytes_to_gb_float(r["allocated_bytes"])
        used_gb = bytes_to_gb_float(r["used_bytes"])

        if is_tunnel:
            row_data = [
                r["user_name"],
                allocated_gb,
                used_gb,
                r["duration_days"],
                r["remaining_time_str"],
                r["reset_count"],
                r["notes"],
            ]
        else:
            row_data = [
                r["user_name"],
                allocated_gb,
                used_gb,
                r["duration_days"],
                r["remaining_time_str"],
                r["notes"],
            ]

        ws.append(row_data)
        ws.row_dimensions[current_row].height = 22

        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=current_row, column=col_idx)
            cell.font = BODY_FONT
            cell.border = BORDER_THIN
            if col_idx in (1, len(headers)):
                cell.alignment = ALIGN_RIGHT
            else:
                cell.alignment = ALIGN_CENTER

        current_row += 1

    num_data_rows = len(rows)
    if num_data_rows > 0:
        sum_allocated_formula = f"=SUM(B2:B{current_row - 1})"
        sum_used_formula = f"=SUM(C2:C{current_row - 1})"
    else:
        sum_allocated_formula = 0
        sum_used_formula = 0

    row_sum_alloc = ["مجموع حجم تنظیم‌شده", sum_allocated_formula] + [
        "" for _ in range(len(headers) - 2)
    ]
    ws.append(row_sum_alloc)
    ws.row_dimensions[current_row].height = 24

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=current_row, column=col_idx)
        cell.fill = TOTAL_FILL
        cell.font = TOTAL_FONT
        cell.border = BORDER_THIN
        cell.alignment = ALIGN_CENTER if col_idx == 2 else ALIGN_RIGHT

    current_row += 1

    row_sum_used = ["مجموع حجم مصرفی", "", sum_used_formula] + ["" for _ in range(len(headers) - 3)]
    ws.append(row_sum_used)
    ws.row_dimensions[current_row].height = 24

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=current_row, column=col_idx)
        cell.fill = TOTAL_FILL
        cell.font = TOTAL_FONT
        cell.border = BORDER_DOUBLE_BOTTOM
        cell.alignment = ALIGN_CENTER if col_idx == 3 else ALIGN_RIGHT

    for i, w in enumerate(col_widths, start=1):
        col_letter = get_column_letter(i)
        ws.column_dimensions[col_letter].width = w

    now_j = jdatetime.datetime.now()
    date_str = now_j.strftime("%Y-%m-%d_%H-%M")
    status_suffix = "final" if is_closed else "active"
    filename = f"billing_{section}_{date_str}_{status_suffix}.xlsx"

    buffer = BytesIO()
    wb.save(buffer)
    excel_bytes = buffer.getvalue()
    buffer.close()

    return excel_bytes, filename


def save_billing_excel(excel_bytes: bytes, filename: str, output_dir: str) -> str:

    os.makedirs(output_dir, exist_ok=True)
    file_path = os.path.join(output_dir, filename)
    with open(file_path, "wb") as f:
        f.write(excel_bytes)
    return file_path

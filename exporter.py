import os
import time
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from pathlib import Path


def export_xlsx(rows, out_dir='output', filename=None):
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    if not filename:
        timestamp = time.strftime('%Y%m%d_%H%M%S')
        filename = f'leads_{timestamp}.xlsx'
    out_path = Path(out_dir) / filename

    wb = Workbook()
    ws = wb.active
    ws.title = 'Leads'

    headers = ['name', 'phone', 'website', 'rating', 'reviews', 'category', 'address', 'url', 'source_query']
    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill('solid', fgColor='4F81BD')

    # write header
    for col, h in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal='center')

    # write rows
    for r_idx, row in enumerate(rows, start=2):
        for c_idx, h in enumerate(headers, start=1):
            ws.cell(row=r_idx, column=c_idx, value=row.get(h, ''))

    # simple autosize
    for col in ws.columns:
        max_length = 0
        col_letter = col[0].column_letter
        for cell in col:
            try:
                val = str(cell.value or '')
            except Exception:
                val = ''
            if len(val) > max_length:
                max_length = len(val)
        ws.column_dimensions[col_letter].width = min(60, max(10, max_length + 2))

    wb.save(out_path)
    return str(out_path)

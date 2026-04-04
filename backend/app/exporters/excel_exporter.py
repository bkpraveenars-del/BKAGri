"""Excel export with 3 sheets: Raw Data, Analysis Results, Charts."""
import base64
import io
import logging

import openpyxl
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.drawing.image import Image as XLImage

logger = logging.getLogger(__name__)

PHENO_GREEN = "1a4731"
PHENO_AMBER = "f59e0b"
HEADER_FILL = PatternFill("solid", fgColor=PHENO_GREEN)
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
ACCENT_FILL = PatternFill("solid", fgColor=PHENO_AMBER)


def generate_excel_report(result_data: dict, charts: dict, raw_df=None) -> bytes:
    wb = openpyxl.Workbook()

    # Sheet 1: Raw Data
    ws1 = wb.active
    ws1.title = "Raw Data"
    if raw_df is not None:
        try:
            _write_dataframe(ws1, raw_df)
        except Exception as e:
            logger.warning(f"Could not write raw data: {e}")
            ws1["A1"] = "Raw data unavailable"
    else:
        ws1["A1"] = "No raw data available"

    # Sheet 2: Analysis Results
    ws2 = wb.create_sheet("Analysis Results")
    tables = result_data.get("tables", [])
    current_row = 1
    for table in tables:
        title = table.get("title", "Results")
        columns = table.get("columns", [])
        rows = table.get("rows", [])

        # Title row (amber)
        title_cell = ws2.cell(row=current_row, column=1, value=title)
        title_cell.font = Font(bold=True, size=13, color="FFFFFF")
        title_cell.fill = ACCENT_FILL
        if columns:
            ws2.merge_cells(start_row=current_row, start_column=1,
                             end_row=current_row, end_column=len(columns))
        current_row += 1

        # Header row (green)
        for col_idx, col_name in enumerate(columns, start=1):
            cell = ws2.cell(row=current_row, column=col_idx, value=col_name)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = Alignment(horizontal="center")
        current_row += 1

        # Data rows
        for data_row in rows:
            for col_idx, value in enumerate(data_row, start=1):
                cell = ws2.cell(row=current_row, column=col_idx, value=value)
                cell.alignment = Alignment(horizontal="center")
            current_row += 1

        # Gap between tables
        current_row += 2

    # Auto-fit columns in results sheet
    for col in ws2.columns:
        max_len = max((len(str(cell.value or "")) for cell in col), default=10)
        ws2.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, 40)

    # Sheet 3: Charts
    ws3 = wb.create_sheet("Charts")
    ws3["A1"].value = "PHENOVISTA — Charts & Visualizations"
    ws3["A1"].font = Font(bold=True, size=14, color=PHENO_GREEN)
    chart_row = 3
    chart_col = 1

    for i, (chart_name, b64_data) in enumerate(charts.items()):
        if not b64_data:
            continue
        try:
            png_bytes = base64.b64decode(b64_data)
            img = XLImage(io.BytesIO(png_bytes))
            img.width = 480
            img.height = 300
            cell_ref = f"{get_column_letter(chart_col)}{chart_row}"
            # Chart title above image
            title_cell = ws3.cell(row=chart_row - 1, column=chart_col, value=chart_name.replace("_", " ").title())
            title_cell.font = Font(bold=True, color=PHENO_GREEN)
            ws3.add_image(img, cell_ref)
            chart_row += 23  # Move down for next chart
        except Exception as e:
            logger.warning(f"Could not embed chart {chart_name}: {e}")

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.read()


def _write_dataframe(ws, df):
    """Write a pandas DataFrame to a worksheet with styled headers."""
    headers = df.columns.tolist()
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"

    for row_idx, row in enumerate(df.itertuples(index=False), start=2):
        for col_idx, value in enumerate(row, start=1):
            ws.cell(row=row_idx, column=col_idx, value=value)

    # Auto-fit columns
    for col in ws.columns:
        max_len = max((len(str(cell.value or "")) for cell in col), default=10)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, 40)

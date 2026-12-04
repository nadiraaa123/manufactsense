"""Tabular export helpers (CSV / Excel)."""
import csv
import io
from collections.abc import Iterable

from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="1E293B")
HEADER_FONT = Font(color="FFFFFF", bold=True)


def to_csv_bytes(rows: list[dict], columns: list[str] | None = None) -> bytes:
    columns = columns or (list(rows[0].keys()) if rows else [])
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def write_sheet(ws, rows: list[dict], columns: list[str] | None = None, title_rows: Iterable[str] = ()) -> None:
    columns = columns or (list(rows[0].keys()) if rows else [])
    r = 1
    for t in title_rows:
        ws.cell(row=r, column=1, value=t).font = Font(bold=r == 1, size=12 if r == 1 else 10)
        r += 1
    if title_rows:
        r += 1
    for c, name in enumerate(columns, start=1):
        cell = ws.cell(row=r, column=c, value=name)
        cell.fill, cell.font, cell.alignment = HEADER_FILL, HEADER_FONT, Alignment(horizontal="center")
    for row in rows:
        r += 1
        for c, name in enumerate(columns, start=1):
            ws.cell(row=r, column=c, value=row.get(name))
    for c, name in enumerate(columns, start=1):
        width = max([len(str(name))] + [len(str(row.get(name, ""))) for row in rows[:500]])
        ws.column_dimensions[get_column_letter(c)].width = min(max(width + 2, 10), 48)
    ws.freeze_panes = ws.cell(row=r - len(rows) + 1 if rows else r + 1, column=1)


def to_xlsx_bytes(sheets: dict[str, list[dict]], titles: dict[str, list[str]] | None = None) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(title=name[:31])
        write_sheet(ws, rows, title_rows=(titles or {}).get(name, []))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def file_response(content: bytes, filename: str) -> StreamingResponse:
    media = {
        "csv": "text/csv; charset=utf-8",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pdf": "application/pdf",
    }[filename.rsplit(".", 1)[-1]]
    return StreamingResponse(io.BytesIO(content), media_type=media,
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})

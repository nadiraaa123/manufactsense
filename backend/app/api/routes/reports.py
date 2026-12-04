from typing import Literal

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession, Filter
from app.services.reporting.export import file_response, to_csv_bytes, to_xlsx_bytes
from app.services.reporting.report import build_report, render_pdf, report_sheets

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/summary")
def summary(db: DbSession, user: CurrentUser, f: Filter) -> dict:
    return build_report(db, f)


@router.get("/export")
def export(db: DbSession, user: CurrentUser, f: Filter, format: Literal["pdf", "xlsx", "csv"] = "pdf"):
    report = build_report(db, f)
    name = f"manusense_report_{f.start}_{f.end}"
    if format == "pdf":
        return file_response(render_pdf(report), f"{name}.pdf")
    sheets = report_sheets(report)
    if format == "csv":
        return file_response(to_csv_bytes(sheets["KPIs"]), f"{name}.csv")
    return file_response(to_xlsx_bytes(sheets, {"KPIs": [f"ManuSense operational report — {report['organization']}",
                                                         f"Period {f.start} to {f.end}; previous {report['period']['previous_start']} to {report['period']['previous_end']}",
                                                         report["data_note"]]}), f"{name}.xlsx")

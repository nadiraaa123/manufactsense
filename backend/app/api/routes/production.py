from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.api.dependencies import CurrentUser, DbSession, Filter, filter_echo
from app.models import Machine, Product, ProductionLine, ProductionRecord
from app.services.analytics import production as prod
from app.services.reporting.export import file_response, to_csv_bytes, to_xlsx_bytes

router = APIRouter(prefix="/production", tags=["production"])


@router.get("/summary")
def summary(db: DbSession, user: CurrentUser, f: Filter) -> dict:
    current, previous = prod.kpis(db, f), prod.kpis(db, f.previous())
    return {
        "filter": filter_echo(f),
        "kpis": prod.compare(current, previous, ["actual_units", "target_units", "target_achievement", "good_units", "oee",
                                                 "availability", "performance", "quality", "downtime_minutes"]),
        "trend": prod.timeseries(db, f, "day" if f.days <= 92 else "week"),
        "losses": prod.downtime_losses(db, f),
        "waterfall": prod.loss_waterfall(current),
        "insights": prod.interpret(current, previous, f),
    }


@router.get("/breakdown")
def breakdown(db: DbSession, user: CurrentUser, f: Filter,
              by: Literal["machine", "line", "shift", "category", "product"] = "machine") -> dict:
    return {"filter": filter_echo(f), "by": by, "rows": prod.breakdown(db, f, by)}


def _records(db, f, limit: int | None = None) -> list[dict]:
    stmt = (select(ProductionRecord, Machine.code, ProductionLine.code.label("line"), Product.sku, Product.category)
            .join(Machine, Machine.id == ProductionRecord.machine_id).join(ProductionLine, ProductionLine.id == Machine.line_id)
            .join(Product, Product.id == ProductionRecord.product_id))
    stmt = prod.apply_filter(stmt, f).order_by(ProductionRecord.production_date, Machine.code, ProductionRecord.shift)
    if limit:
        stmt = stmt.limit(limit)
    return [{"date": r.ProductionRecord.production_date.isoformat(), "shift": r.ProductionRecord.shift, "line": r.line,
             "machine": r.code, "product_sku": r.sku, "category": r.category,
             "planned_minutes": r.ProductionRecord.planned_minutes, "downtime_minutes": r.ProductionRecord.downtime_minutes,
             "downtime_reason": r.ProductionRecord.downtime_reason, "target_units": r.ProductionRecord.target_units,
             "actual_units": r.ProductionRecord.actual_units, "good_units": r.ProductionRecord.good_units,
             "source": r.ProductionRecord.source} for r in db.execute(stmt)]


@router.get("/records")
def records(db: DbSession, user: CurrentUser, f: Filter, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=500)) -> dict:
    rows = _records(db, f)
    start = (page - 1) * page_size
    return {"total": len(rows), "page": page, "page_size": page_size, "rows": rows[start:start + page_size]}


@router.get("/export")
def export(db: DbSession, user: CurrentUser, f: Filter, format: Literal["csv", "xlsx"] = "csv"):
    rows = _records(db, f)
    if len(rows) > 200_000:
        raise HTTPException(status_code=413, detail="Selection too large; narrow the date range")
    name = f"manusense_production_{f.start}_{f.end}"
    if format == "csv":
        return file_response(to_csv_bytes(rows), f"{name}.csv")
    summary_rows = [{"dimension": "line", **{k: v for k, v in r.items() if k in ("label", "actual_units", "target_units", "oee", "availability", "performance", "quality")}}
                    for r in prod.breakdown(db, f, "line")]
    return file_response(to_xlsx_bytes({"Summary by line": summary_rows, "Shift records": rows},
                                       {"Summary by line": [f"ManuSense production summary {f.start} to {f.end}", "Source: synthetic demo data"]}),
                         f"{name}.xlsx")

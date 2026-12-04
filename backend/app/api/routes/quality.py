from typing import Literal

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession, Filter, filter_echo
from app.services.analytics import production as prod
from app.services.analytics import quality

router = APIRouter(prefix="/quality", tags=["quality"])


@router.get("/summary")
def summary(db: DbSession, user: CurrentUser, f: Filter) -> dict:
    cur, prev = quality.summary(db, f), quality.summary(db, f.previous())
    return {
        "filter": filter_echo(f),
        "kpis": prod.compare(cur, prev, ["inspected_units", "defective_units", "defect_rate", "first_pass_yield",
                                         "reworked_units", "scrapped_units", "final_yield"]),
        "trend": quality.trend(db, f, "day" if f.days <= 92 else "week"),
        "categories": quality.defect_categories(db, f),
        "insights": quality.insights(db, f),
    }


@router.get("/breakdown")
def breakdown(db: DbSession, user: CurrentUser, f: Filter, by: Literal["machine", "line", "shift", "category"] = "line") -> dict:
    return {"filter": filter_echo(f), "by": by, "rows": quality.by_dimension(db, f, by)}

from typing import Literal

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, DbSession, Filter, filter_echo
from app.services.analytics import energy
from app.services.analytics import production as prod

router = APIRouter(prefix="/energy", tags=["energy"])

ASSUMPTIONS = [
    "Energy values are synthetic estimates derived from simulated spindle power, idle draw (18% of rated power) and "
    "standby draw during maintenance. They are not factory meter readings.",
    "Estimated cost = kWh × the facility tariff configured in Settings (flat rate, no demand charges or time-of-use pricing).",
    "Energy intensity = total kWh ÷ units produced over the same machine-shifts.",
]


@router.get("/summary")
def summary(db: DbSession, user: CurrentUser, f: Filter) -> dict:
    cur, prev = energy.summary(db, f), energy.summary(db, f.previous())
    return {
        "filter": filter_echo(f),
        "kpis": prod.compare(cur, prev, ["kwh_total", "kwh_per_unit", "estimated_cost", "idle_share", "peak_kw", "cost_per_unit"]),
        "tariff": {"price_per_kwh": cur["price_per_kwh"], "currency": cur["currency"]},
        "trend": energy.trend(db, f),
        "by_line": energy.by_dimension(db, f, "line"),
        "assumptions": ASSUMPTIONS,
    }


@router.get("/breakdown")
def breakdown(db: DbSession, user: CurrentUser, f: Filter, by: Literal["machine", "line", "shift"] = "machine") -> dict:
    return {"filter": filter_echo(f), "by": by, "rows": energy.by_dimension(db, f, by)}

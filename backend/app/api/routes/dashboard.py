from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.dependencies import CurrentUser, DbSession, Filter, filter_echo
from app.models import Machine, MachineEvent
from app.services.analytics import production as prod
from app.services.analytics import quality

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

KPI_KEYS = ["actual_units", "target_achievement", "oee", "availability", "performance", "quality", "defect_rate",
            "downtime_minutes", "energy_kwh", "energy_per_unit_kwh"]


@router.get("/summary", summary="Executive KPIs with previous-period comparison and trends")
def summary(db: DbSession, user: CurrentUser, f: Filter) -> dict:
    current, previous = prod.kpis(db, f), prod.kpis(db, f.previous())
    status_q = select(Machine.status, func.count()).group_by(Machine.status)
    if f.line_id:
        status_q = status_q.where(Machine.line_id == f.line_id)
    events_q = (select(MachineEvent, Machine).join(Machine).where(func.date(MachineEvent.occurred_at).between(f.start, f.end))
                .order_by(MachineEvent.occurred_at.desc()).limit(8))
    if f.line_id:
        events_q = events_q.where(Machine.line_id == f.line_id)
    return {
        "filter": filter_echo(f),
        "kpis": prod.compare(current, previous, KPI_KEYS),
        "has_previous": previous["records"] > 0,
        "trend": prod.timeseries(db, f, "day" if f.days <= 62 else "week"),
        "by_line": prod.breakdown(db, f, "line"),
        "machine_status": {s: n for s, n in db.execute(status_q)},
        "quality_trend": quality.trend(db, f, "day" if f.days <= 62 else "week"),
        "recent_events": [{"id": e.id, "machine_id": m.id, "machine_code": m.code, "occurred_at": e.occurred_at.isoformat(),
                           "event_type": e.event_type, "severity": e.severity, "message": e.message, "source": e.source}
                          for e, m in db.execute(events_q)],
        "insights": prod.interpret(current, previous, f),
    }

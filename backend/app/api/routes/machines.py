from datetime import UTC, datetime, time, timedelta

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select

from app.api.dependencies import CurrentUser, DateFilter, DbSession, Filter, filter_echo
from app.models import AnomalyEvent, Machine, MachineEvent, MachineReading, MaintenanceRecord, Prediction, ProductionLine
from app.services.analytics import production as prod
from app.services.scoring_service import active_model

router = APIRouter(prefix="/machines", tags=["machines"])


def _reading_dict(r: MachineReading | None) -> dict | None:
    if not r:
        return None
    return {"recorded_at": r.recorded_at.isoformat(), "air_temperature_k": float(r.air_temperature_k),
            "process_temperature_k": float(r.process_temperature_k), "rotational_speed_rpm": r.rotational_speed_rpm,
            "torque_nm": float(r.torque_nm), "tool_wear_min": r.tool_wear_min, "source": r.source}


def _latest_predictions(db) -> dict[int, Prediction]:
    model = active_model(db)
    if not model:
        return {}
    sub = (select(Prediction.machine_id, func.max(Prediction.predicted_at).label("t"))
           .where(Prediction.model_id == model.id).group_by(Prediction.machine_id).subquery())
    rows = db.execute(select(Prediction).join(sub, (sub.c.machine_id == Prediction.machine_id) & (sub.c.t == Prediction.predicted_at))
                      .where(Prediction.model_id == model.id)).scalars().all()
    return {p.machine_id: p for p in rows}


@router.get("")
def list_machines(db: DbSession, user: CurrentUser, f: Filter) -> dict:
    machines = db.execute(select(Machine, ProductionLine).join(ProductionLine).order_by(Machine.code)).all()
    preds = _latest_predictions(db)
    perf = {r["code"]: r for r in prod.breakdown(db, f, "machine")}
    latest_sub = select(MachineReading.machine_id, func.max(MachineReading.recorded_at).label("t")).group_by(MachineReading.machine_id).subquery()
    readings = {r.machine_id: r for r in db.execute(select(MachineReading).join(
        latest_sub, (latest_sub.c.machine_id == MachineReading.machine_id) & (latest_sub.c.t == MachineReading.recorded_at))).scalars()}
    rows = []
    for m, line in machines:
        if f.line_id and m.line_id != f.line_id:
            continue
        p = preds.get(m.id)
        k = perf.get(m.code, {})
        rows.append({
            "id": m.id, "code": m.code, "name": m.name, "machine_type": m.machine_type, "line": {"id": line.id, "code": line.code, "name": line.name},
            "status": m.status, "operating_hours": float(m.operating_hours), "quality_variant": m.quality_variant,
            "latest_reading": _reading_dict(readings.get(m.id)),
            "risk": {"probability": p.probability, "risk_level": p.risk_level, "predicted_at": p.predicted_at.isoformat()} if p else None,
            "oee": k.get("oee"), "availability": k.get("availability"), "actual_units": k.get("actual_units"),
            "utilization": (k["run_minutes"] / k["planned_minutes"]) if k.get("planned_minutes") else None,
        })
    return {"filter": filter_echo(f), "rows": rows}


def _get_machine(db, machine_id: int) -> Machine:
    m = db.get(Machine, machine_id)
    if not m:
        raise HTTPException(status_code=404, detail="Machine not found")
    return m


@router.get("/{machine_id}")
def machine_detail(machine_id: int, db: DbSession, user: CurrentUser, f: DateFilter) -> dict:
    m = _get_machine(db, machine_id)
    line = db.get(ProductionLine, m.line_id)
    fm = type(f)(start=f.start, end=f.end, machine_id=m.id, shift=f.shift)
    k = prod.kpis(db, fm)
    p = _latest_predictions(db).get(m.id)
    latest = db.execute(select(MachineReading).where(MachineReading.machine_id == m.id).order_by(MachineReading.recorded_at.desc())).scalars().first()
    open_job = db.execute(select(MaintenanceRecord).where(MaintenanceRecord.machine_id == m.id, MaintenanceRecord.ended_at.is_(None))).scalars().first()
    last_maint = db.execute(select(MaintenanceRecord).where(MaintenanceRecord.machine_id == m.id, MaintenanceRecord.maintenance_type != "tool_change")
                            .order_by(MaintenanceRecord.started_at.desc())).scalars().first()
    return {
        "filter": filter_echo(f),
        "machine": {"id": m.id, "code": m.code, "name": m.name, "machine_type": m.machine_type, "manufacturer": m.manufacturer,
                    "commissioned_on": m.commissioned_on.isoformat() if m.commissioned_on else None,
                    "ideal_cycle_time_sec": float(m.ideal_cycle_time_sec), "rated_power_kw": float(m.rated_power_kw),
                    "status": m.status, "operating_hours": float(m.operating_hours), "quality_variant": m.quality_variant,
                    "line": {"id": line.id, "code": line.code, "name": line.name}},
        "kpis": {**k, "utilization": k["run_minutes"] / k["planned_minutes"] if k["planned_minutes"] else None},
        "latest_reading": _reading_dict(latest),
        "prediction": _prediction_dict(p),
        "open_maintenance": _maint_dict(open_job),
        "last_maintenance": _maint_dict(last_maint),
        "performance_trend": prod.timeseries(db, fm, "day" if f.days <= 92 else "week"),
    }


def _prediction_dict(p: Prediction | None) -> dict | None:
    if not p:
        return None
    return {"id": p.id, "probability": p.probability, "risk_level": p.risk_level, "predicted_at": p.predicted_at.isoformat(),
            "contributing_factors": p.contributing_factors, "recommended_action": p.recommended_action,
            "model": {"id": p.model.id, "algorithm": p.model.algorithm, "version": p.model.version}}


def _maint_dict(r: MaintenanceRecord | None) -> dict | None:
    if not r:
        return None
    return {"id": r.id, "maintenance_type": r.maintenance_type, "started_at": r.started_at.isoformat(),
            "ended_at": r.ended_at.isoformat() if r.ended_at else None, "downtime_minutes": r.downtime_minutes,
            "description": r.description, "technician": r.technician, "cost": float(r.cost) if r.cost is not None else None,
            "source": r.source}


def _window(f) -> tuple[datetime, datetime]:
    return datetime.combine(f.start, time.min, UTC), datetime.combine(f.end + timedelta(days=1), time.min, UTC)


@router.get("/{machine_id}/readings")
def readings(machine_id: int, db: DbSession, user: CurrentUser, f: DateFilter) -> dict:
    _get_machine(db, machine_id)
    lo, hi = _window(f)
    rows = db.execute(select(MachineReading).where(MachineReading.machine_id == machine_id, MachineReading.recorded_at >= lo,
                                                   MachineReading.recorded_at < hi).order_by(MachineReading.recorded_at)).scalars().all()
    preds = {p.reading_id: p for p in db.execute(select(Prediction).where(Prediction.machine_id == machine_id)).scalars()}
    out = []
    for r in rows:
        d = _reading_dict(r)
        d["temp_diff_k"] = round(d["process_temperature_k"] - d["air_temperature_k"], 2)
        d["power_w"] = round(d["torque_nm"] * d["rotational_speed_rpm"] * 0.10472, 0)
        p = preds.get(r.id)
        d["risk_probability"] = p.probability if p else None
        out.append(d)
    return {"filter": filter_echo(f), "rows": out,
            "note": "Condition readings are synthetic snapshots (one per shift) using the AI4I 2020 variables. No live sensor connectivity."}


@router.get("/{machine_id}/events")
def events(machine_id: int, db: DbSession, user: CurrentUser, f: DateFilter, limit: int = Query(100, le=500)) -> dict:
    _get_machine(db, machine_id)
    lo, hi = _window(f)
    rows = db.execute(select(MachineEvent).where(MachineEvent.machine_id == machine_id, MachineEvent.occurred_at >= lo,
                                                 MachineEvent.occurred_at < hi).order_by(MachineEvent.occurred_at.desc()).limit(limit)).scalars()
    return {"rows": [{"id": e.id, "occurred_at": e.occurred_at.isoformat(), "event_type": e.event_type, "severity": e.severity,
                      "from_status": e.from_status, "to_status": e.to_status, "message": e.message, "source": e.source} for e in rows]}


@router.get("/{machine_id}/maintenance")
def maintenance(machine_id: int, db: DbSession, user: CurrentUser, f: DateFilter, include_tool_changes: bool = False) -> dict:
    _get_machine(db, machine_id)
    lo, hi = _window(f)
    stmt = select(MaintenanceRecord).where(MaintenanceRecord.machine_id == machine_id, MaintenanceRecord.started_at >= lo,
                                           MaintenanceRecord.started_at < hi)
    if not include_tool_changes:
        stmt = stmt.where(MaintenanceRecord.maintenance_type != "tool_change")
    rows = db.execute(stmt.order_by(MaintenanceRecord.started_at.desc())).scalars().all()
    totals = db.execute(select(MaintenanceRecord.maintenance_type, func.count(), func.sum(MaintenanceRecord.downtime_minutes))
                        .where(MaintenanceRecord.machine_id == machine_id, MaintenanceRecord.started_at >= lo, MaintenanceRecord.started_at < hi)
                        .group_by(MaintenanceRecord.maintenance_type)).all()
    return {"rows": [_maint_dict(r) for r in rows],
            "totals": [{"maintenance_type": t, "count": int(c), "downtime_minutes": int(d or 0)} for t, c, d in totals]}


@router.get("/{machine_id}/anomalies")
def anomalies(machine_id: int, db: DbSession, user: CurrentUser) -> dict:
    _get_machine(db, machine_id)
    rows = db.execute(select(AnomalyEvent).where(AnomalyEvent.machine_id == machine_id).order_by(AnomalyEvent.observed_at.desc())).scalars()
    return {"rows": [{"id": a.id, "domain": a.domain, "observed_at": a.observed_at.isoformat(), "severity": a.severity,
                      "anomaly_score": a.anomaly_score, "explanation": a.explanation, "status": a.status} for a in rows]}

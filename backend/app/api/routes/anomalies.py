from datetime import UTC, datetime, time, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select

from app.api.dependencies import CurrentUser, DbSession, Filter, filter_echo, require_roles
from app.models import AnomalyEvent, Machine
from app.schemas.maintenance import AnomalyStatusUpdate

router = APIRouter(prefix="/anomalies", tags=["anomaly detection"])

METHOD = {
    "algorithm": "Isolation Forest (scikit-learn), 300 trees, fixed seed",
    "inputs": {
        "machine_condition": "Per-shift condition readings: temperature difference, rotational speed, torque, mechanical power",
        "production": "Daily output per run hour", "downtime": "Daily downtime minutes",
        "energy": "Daily energy per unit and idle-energy share", "quality": "Daily defect rate and output per run hour",
    },
    "normalisation": "Each machine is compared with its own median using robust z-scores (median absolute deviation).",
    "severity": "High: deviation ≥ 6 robust SD or very isolated score; Medium: ≥ 4 robust SD; Low: otherwise.",
    "limitations": [
        "Unsupervised: an anomaly is statistically unusual, not necessarily a fault.",
        "The expected anomaly share (contamination 0.5–0.8%) is an assumption, so a fixed number of points is always flagged.",
        "Baselines include the anomalous periods themselves; long degradations can shift the baseline.",
        "Runs on synthetic demo data — patterns are illustrative.",
    ],
}


@router.get("")
def list_anomalies(db: DbSession, user: CurrentUser, f: Filter,
                   domain: str | None = None, severity: Literal["low", "medium", "high"] | None = None,
                   status: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=200)) -> dict:
    lo, hi = datetime.combine(f.start, time.min, UTC), datetime.combine(f.end + timedelta(days=1), time.min, UTC)
    stmt = select(AnomalyEvent, Machine).join(Machine).where(AnomalyEvent.observed_at >= lo, AnomalyEvent.observed_at < hi)
    if f.machine_id:
        stmt = stmt.where(AnomalyEvent.machine_id == f.machine_id)
    if f.line_id:
        stmt = stmt.where(Machine.line_id == f.line_id)
    if domain:
        stmt = stmt.where(AnomalyEvent.domain == domain)
    if severity:
        stmt = stmt.where(AnomalyEvent.severity == severity)
    if status:
        stmt = stmt.where(AnomalyEvent.status == status)
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar()
    rows = db.execute(stmt.order_by(AnomalyEvent.observed_at.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    by_domain = db.execute(select(AnomalyEvent.domain, AnomalyEvent.severity, func.count()).join(Machine)
                           .where(AnomalyEvent.observed_at >= lo, AnomalyEvent.observed_at < hi)
                           .group_by(AnomalyEvent.domain, AnomalyEvent.severity)).all()
    timeline = db.execute(select(func.date(AnomalyEvent.observed_at).label("d"), func.count()).join(Machine)
                          .where(AnomalyEvent.observed_at >= lo, AnomalyEvent.observed_at < hi)
                          .group_by("d").order_by("d")).all()
    return {
        "filter": filter_echo(f), "total": total, "page": page, "page_size": page_size,
        "rows": [{"id": a.id, "machine_id": m.id, "machine_code": m.code, "machine_name": m.name, "domain": a.domain,
                  "observed_at": a.observed_at.isoformat(), "severity": a.severity, "anomaly_score": a.anomaly_score,
                  "explanation": a.explanation, "status": a.status, "features": a.features} for a, m in rows],
        "counts": [{"domain": d, "severity": s, "count": int(n)} for d, s, n in by_domain],
        "timeline": [{"date": d.isoformat(), "count": int(n)} for d, n in timeline],
        "method": METHOD,
    }


@router.patch("/{anomaly_id}")
def update_status(anomaly_id: int, body: AnomalyStatusUpdate, db: DbSession,
                  user=Depends(require_roles("admin", "analyst"))) -> dict:
    a = db.get(AnomalyEvent, anomaly_id)
    if not a:
        raise HTTPException(status_code=404, detail="Anomaly not found")
    a.status = body.status
    db.commit()
    return {"id": a.id, "status": a.status}

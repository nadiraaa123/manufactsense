"""Batch scoring: failure-risk predictions, anomaly detection and machine status derivation."""
from __future__ import annotations

import logging
from datetime import timedelta

import pandas as pd
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.ml import anomaly
from app.ml.inference.failure_predictor import FailurePredictor
from app.models import AnomalyEvent, Machine, MachineEvent, MachineReading, MaintenanceRecord, MLModel, Notification, Prediction

log = logging.getLogger(__name__)


def active_model(db: Session) -> MLModel | None:
    return db.execute(select(MLModel).where(MLModel.is_active.is_(True)).order_by(MLModel.id.desc())).scalars().first()


def run_predictions(db: Session, predictor: FailurePredictor, model_row: MLModel, lookback_days: int = 30) -> int:
    latest = db.execute(select(func.max(MachineReading.recorded_at))).scalar()
    if latest is None:
        return 0
    since = latest - timedelta(days=lookback_days)
    rows = db.execute(
        select(MachineReading, Machine.quality_variant).join(Machine, Machine.id == MachineReading.machine_id)
        .where(MachineReading.recorded_at >= since).order_by(MachineReading.machine_id, MachineReading.recorded_at)
    ).all()
    db.execute(delete(Prediction).where(Prediction.model_id == model_row.id))
    inputs = []
    for reading, variant in rows:
        inputs.append({"product_type": variant, "air_temperature_k": float(reading.air_temperature_k),
                  "process_temperature_k": float(reading.process_temperature_k),
                  "rotational_speed_rpm": int(reading.rotational_speed_rpm), "torque_nm": float(reading.torque_nm),
                  "tool_wear_min": int(reading.tool_wear_min)})
    records = []
    for (reading, _), result in zip(rows, predictor.predict_many(inputs), strict=True):
        records.append(Prediction(machine_id=reading.machine_id, model_id=model_row.id, reading_id=reading.id,
                                  predicted_at=reading.recorded_at, probability=result.probability,
                                  risk_level=result.risk_level, contributing_factors=result.contributing_factors,
                                  recommended_action=result.recommended_action))
    db.add_all(records)
    db.flush()
    return len(records)


CONDITION_SQL = """
SELECT r.id, r.machine_id, r.recorded_at AS observed_at,
       (r.process_temperature_k - r.air_temperature_k)::float AS temp_diff_k,
       r.rotational_speed_rpm::float AS rotational_speed_rpm, r.torque_nm::float AS torque_nm,
       (r.torque_nm * r.rotational_speed_rpm * 2 * pi() / 60)::float AS power_w
FROM machine_readings r ORDER BY r.machine_id, r.recorded_at
"""

OPERATIONS_SQL = """
WITH p AS (
  SELECT machine_id, production_date AS d, SUM(planned_minutes - downtime_minutes) AS run_min,
         SUM(downtime_minutes) AS downtime_minutes, SUM(actual_units) AS units, SUM(actual_units - good_units) AS defects
  FROM production_records GROUP BY machine_id, production_date),
e AS (
  SELECT machine_id, record_date AS d, SUM(kwh_total) AS kwh, SUM(kwh_idle) AS idle
  FROM energy_records GROUP BY machine_id, record_date)
SELECT p.machine_id, p.d AS observed_date,
       CASE WHEN p.run_min > 0 THEN p.units * 60.0 / p.run_min ELSE 0 END::float AS units_per_run_hour,
       p.downtime_minutes::float AS downtime_minutes,
       CASE WHEN p.units > 0 THEN e.kwh / p.units ELSE NULL END::float AS kwh_per_unit,
       CASE WHEN e.kwh > 0 THEN e.idle / e.kwh ELSE 0 END::float AS idle_kwh_share,
       CASE WHEN p.units > 0 THEN p.defects::float / p.units ELSE 0 END AS defect_rate
FROM p JOIN e ON e.machine_id = p.machine_id AND e.d = p.d
WHERE p.units > 0
ORDER BY p.machine_id, p.d
"""


def run_anomaly_detection(db: Session) -> dict:
    db.execute(delete(AnomalyEvent))
    counts = {}
    cond = pd.read_sql(text(CONDITION_SQL), db.connection())
    if len(cond) > 50:
        found = anomaly.detect(cond, anomaly.CONDITION_FEATURES, 0.005, lambda _: "machine_condition")
        for _, r in found.iterrows():
            db.add(AnomalyEvent(machine_id=r.machine_id, domain="machine_condition", observed_at=r.observed_at,
                                anomaly_score=r.anomaly_score, severity=r.severity,
                                features={"values": r.features, "drivers": r.drivers,
                                          "investigation": anomaly.INVESTIGATION_STEPS["machine_condition"]},
                                explanation=anomaly.explain(r.drivers, r.features, anomaly.CONDITION_FEATURES)))
        counts["machine_condition"] = len(found)
    ops = pd.read_sql(text(OPERATIONS_SQL), db.connection())
    if len(ops) > 50:
        ops["observed_at"] = pd.to_datetime(ops["observed_date"]).dt.tz_localize("UTC") + pd.Timedelta(hours=12)
        ops = ops.dropna()
        for domain, cols in anomaly.OPERATIONS_DOMAINS.items():
            labels = {c: anomaly.OPERATIONS_LABELS[c] for c in cols}
            found = anomaly.detect(ops, labels, 0.008, lambda _f, d=domain: d)
            for _, r in found.iterrows():
                db.add(AnomalyEvent(machine_id=r.machine_id, domain=domain, observed_at=r.observed_at.to_pydatetime(),
                                    anomaly_score=r.anomaly_score, severity=r.severity,
                                    features={"values": r.features, "drivers": r.drivers,
                                              "investigation": anomaly.INVESTIGATION_STEPS[domain]},
                                    explanation=anomaly.explain(r.drivers, r.features, labels)))
            counts[domain] = len(found)
    db.flush()
    return counts


CURRENT_WINDOW = 3  # most recent shift readings considered for "current" risk (one production day)


def current_predictions(db: Session, model_row: MLModel | None) -> dict[int, Prediction]:
    """Current risk per machine = highest-scoring of its last CURRENT_WINDOW predictions.

    Single per-shift snapshots are noisy; one day of readings is used so a risky shift is not
    hidden by a calmer one that follows. The same rule drives machine status, so the status badge
    and the risk shown next to it always agree.
    """
    if not model_row:
        return {}
    ranked = (select(Prediction.id, Prediction.machine_id,
                     func.row_number().over(partition_by=Prediction.machine_id, order_by=Prediction.predicted_at.desc()).label("rn"))
              .where(Prediction.model_id == model_row.id).subquery())
    recent = db.execute(select(Prediction).join(ranked, ranked.c.id == Prediction.id).where(ranked.c.rn <= CURRENT_WINDOW)).scalars().all()
    out: dict[int, Prediction] = {}
    for pred in recent:
        cur = out.get(pred.machine_id)
        if cur is None or pred.probability > cur.probability:
            out[pred.machine_id] = pred
    return out


def update_statuses(db: Session, model_row: MLModel | None) -> dict[str, str]:
    """Derive current status: open maintenance > high risk (critical) > medium risk or recent high anomaly (warning)."""
    machines = db.execute(select(Machine)).scalars().all()
    latest_reading_at = db.execute(select(func.max(MachineReading.recorded_at))).scalar()
    org_id = db.execute(text("SELECT id FROM organizations ORDER BY id LIMIT 1")).scalar()
    current = current_predictions(db, model_row)
    statuses = {}
    for m in machines:
        open_job = db.execute(select(MaintenanceRecord.id).where(MaintenanceRecord.machine_id == m.id,
                                                                  MaintenanceRecord.ended_at.is_(None))).first()
        latest_pred = current.get(m.id)
        recent_high = None
        if latest_reading_at:
            recent_high = db.execute(select(AnomalyEvent.id).where(
                AnomalyEvent.machine_id == m.id, AnomalyEvent.severity == "high",
                AnomalyEvent.observed_at >= latest_reading_at - timedelta(days=3))).first()
        if open_job:
            new = "maintenance"
        elif latest_pred and latest_pred.risk_level == "high":
            new = "critical"
        elif (latest_pred and latest_pred.risk_level == "medium") or recent_high:
            new = "warning"
        else:
            new = "normal"
        if new != m.status:
            db.add(MachineEvent(machine_id=m.id, occurred_at=latest_reading_at or func.now(), event_type="status_change",
                                severity={"critical": "critical", "warning": "warning"}.get(new, "info"),
                                from_status=m.status, to_status=new, source="model",
                                message=f"Status derived from latest model prediction and anomaly checks: {m.status} → {new}."))
            m.status = new
        statuses[m.code] = new
        if new in ("critical", "warning") and latest_pred and org_id:
            db.add(Notification(organization_id=org_id, severity="critical" if new == "critical" else "warning",
                                title=f"{m.code} {m.name}: {latest_pred.risk_level} failure risk",
                                message=f"Model risk score {latest_pred.probability:.0%}. {latest_pred.recommended_action}",
                                link=f"/machines/{m.id}"))
    db.flush()
    return statuses


def notify_anomalies(db: Session, days: int = 7) -> int:
    org_id = db.execute(text("SELECT id FROM organizations ORDER BY id LIMIT 1")).scalar()
    latest = db.execute(select(func.max(AnomalyEvent.observed_at))).scalar()
    if not latest or not org_id:
        return 0
    rows = db.execute(select(AnomalyEvent, Machine).join(Machine).where(
        AnomalyEvent.severity == "high", AnomalyEvent.observed_at >= latest - timedelta(days=days))).all()
    for a, m in rows:
        db.add(Notification(organization_id=org_id, severity="warning", title=f"High-severity {a.domain.replace('_', ' ')} anomaly on {m.code}",
                            message=a.explanation[:480], link="/maintenance?tab=anomalies"))
    db.flush()
    return len(rows)


def score_all(db: Session, predictor: FailurePredictor | None) -> dict:
    model_row = active_model(db)
    n_pred = run_predictions(db, predictor, model_row) if predictor and model_row else 0
    anomalies = run_anomaly_detection(db)
    db.execute(delete(Notification))
    statuses = update_statuses(db, model_row)
    n_notes = notify_anomalies(db)
    return {"predictions": n_pred, "anomalies": anomalies, "statuses": statuses, "anomaly_notifications": n_notes}

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, func, select

from app.api.dependencies import CurrentUser, DbSession, require_roles
from app.core.config import get_settings
from app.ml.inference.failure_predictor import get_predictor
from app.models import Machine, MLModel, Prediction, ProductionLine
from app.schemas.maintenance import PredictRequest
from app.services.scoring_service import active_model, score_all

router = APIRouter(prefix="/maintenance", tags=["predictive maintenance"])


@router.get("/predictions", summary="Latest failure-risk prediction per machine")
def latest_predictions(db: DbSession, user: CurrentUser) -> dict:
    model = active_model(db)
    if not model:
        return {"model": None, "rows": [], "message": "No trained model registered. Run `python -m scripts.train_model`."}
    sub = (select(Prediction.machine_id, func.max(Prediction.predicted_at).label("t")).where(Prediction.model_id == model.id)
           .group_by(Prediction.machine_id).subquery())
    rows = db.execute(select(Prediction, Machine, ProductionLine).join(sub, (sub.c.machine_id == Prediction.machine_id) & (sub.c.t == Prediction.predicted_at))
                      .join(Machine, Machine.id == Prediction.machine_id).join(ProductionLine, ProductionLine.id == Machine.line_id)
                      .where(Prediction.model_id == model.id).order_by(Prediction.probability.desc())).all()
    peak_sub = (select(Prediction.machine_id, func.max(Prediction.probability).label("peak"), func.count().label("n"),
                       func.sum(case((Prediction.risk_level == "high", 1), else_=0)).label("high_count"))
                .where(Prediction.model_id == model.id).group_by(Prediction.machine_id))
    peaks = {r.machine_id: r for r in db.execute(peak_sub)}
    return {
        "model": _model_dict(model),
        "rows": [{"machine_id": m.id, "machine_code": m.code, "machine_name": m.name, "line": line.name, "status": m.status,
                  "probability": p.probability, "risk_level": p.risk_level, "predicted_at": p.predicted_at.isoformat(),
                  "contributing_factors": p.contributing_factors, "recommended_action": p.recommended_action,
                  "peak_probability_30d": peaks[m.id].peak if m.id in peaks else None,
                  "high_risk_readings_30d": int(peaks[m.id].high_count or 0) if m.id in peaks else 0}
                 for p, m, line in rows],
        "disclaimer": "A prediction is a model risk score from the latest synthetic condition snapshot — not a confirmed failure.",
    }


@router.get("/predictions/{machine_id}/history")
def prediction_history(machine_id: int, db: DbSession, user: CurrentUser) -> dict:
    model = active_model(db)
    if not db.get(Machine, machine_id):
        raise HTTPException(status_code=404, detail="Machine not found")
    if not model:
        return {"rows": []}
    rows = db.execute(select(Prediction).where(Prediction.machine_id == machine_id, Prediction.model_id == model.id)
                      .order_by(Prediction.predicted_at)).scalars()
    return {"rows": [{"predicted_at": p.predicted_at.isoformat(), "probability": p.probability, "risk_level": p.risk_level} for p in rows],
            "threshold": model.decision_threshold}


def _model_dict(m: MLModel) -> dict:
    return {"id": m.id, "name": m.name, "version": m.version, "algorithm": m.algorithm, "trained_at": m.trained_at.isoformat(),
            "decision_threshold": m.decision_threshold, "metrics": m.metrics}


@router.get("/model", summary="Active model, comparison with alternatives, evaluation report")
def model_report(db: DbSession, user: CurrentUser) -> dict:
    model = active_model(db)
    path = get_settings().artifacts_dir / "failure_model_report.json"
    if not model or not path.exists():
        raise HTTPException(status_code=404, detail="No trained model. Run `python -m scripts.train_model`.")
    report = json.loads(path.read_text())
    candidates = db.execute(select(MLModel).where(MLModel.version == model.version).order_by(MLModel.id)).scalars().all()
    return {"active": _model_dict(model), "candidates": [_model_dict(c) | {"is_active": c.is_active} for c in candidates],
            "report": {k: report[k] for k in ("dataset", "split", "excluded_columns", "selected_model", "selection_rule",
                                              "feature_importance", "eda", "caveats", "library_versions")},
            "comparison": {k: {"algorithm": v["algorithm"], "feature_set": v["feature_set"], "cv": v["cv"], "test": v["test"],
                               "test_at_0_5": v["test_at_0_5"]} for k, v in report["models"].items()},
            "curves": report["models"][report["selected_model"]]["curves"],
            "risk_levels": {"high": f"probability ≥ {model.decision_threshold:.2f} (decision threshold)",
                            "medium": f"{model.decision_threshold / 3:.2f} ≤ probability < {model.decision_threshold:.2f}",
                            "low": f"probability < {model.decision_threshold / 3:.2f}"}}


@router.post("/predict", summary="Score a manual set of process conditions (what-if analysis)")
def predict(body: PredictRequest, user: CurrentUser) -> dict:
    predictor = get_predictor()
    if predictor is None:
        raise HTTPException(status_code=503, detail="Model artifact not found. Run `python -m scripts.train_model`.")
    result = predictor.predict(body.model_dump())
    return {"probability": result.probability, "risk_level": result.risk_level, "threshold": result.threshold,
            "contributing_factors": result.contributing_factors, "recommended_action": result.recommended_action,
            "out_of_range_inputs": result.out_of_range_inputs, "model_version": result.model_version,
            "disclaimer": "What-if score from a model trained on AI4I 2020; not a confirmed failure."}


@router.post("/rescore", summary="Re-run predictions, anomaly detection and status derivation (admin)")
def rescore(db: DbSession, user=Depends(require_roles("admin"))) -> dict:
    summary = score_all(db, get_predictor())
    db.commit()
    return summary

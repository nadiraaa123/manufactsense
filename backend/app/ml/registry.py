"""Register trained failure-risk models in the `ml_models` table.

Shared by `scripts.train_model` (after training) and `scripts.register_model` (for a committed artefact,
so a deployment can serve the documented model without retraining or installing XGBoost).
"""
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import MLModel

ARTIFACT_RELATIVE_PATH = "app/ml/artifacts/failure_model.joblib"


def register_report(db: Session, report: dict, best_name: str, artifact_rel: str = ARTIFACT_RELATIVE_PATH) -> None:
    """Deactivate existing models and add one row per engineered-feature model; `best_name` becomes active."""
    db.execute(update(MLModel).values(is_active=False))
    for key, res in report["models"].items():
        if res["feature_set"] != "engineered":
            continue
        db.add(MLModel(
            name="Machine failure risk", version=report["version"], algorithm=res["algorithm"],
            artifact_path=artifact_rel if key == best_name else "",
            metrics={"cv": res["cv"], "test": res["test"], "test_at_0_5": res["test_at_0_5"]},
            params={"features": res["features"]}, decision_threshold=res["cv"]["threshold"],
            is_active=key == best_name,
        ))

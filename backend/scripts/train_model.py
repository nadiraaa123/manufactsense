"""Train the failure-risk models on AI4I 2020 and register them.

Usage:  python -m scripts.train_model
"""
import logging
import sys

import pandas as pd
from sqlalchemy import select, update

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.ml.training.train_failure_model import train
from app.models import MLModel, SourceObservation
from app.services.data_import.ai4i import load_ai4i


def load_training_frame(db) -> pd.DataFrame:
    rows = db.execute(select(SourceObservation)).scalars().all()
    if rows:
        cols = [c.name for c in SourceObservation.__table__.columns]
        return pd.DataFrame([{c: getattr(r, c) for c in cols} for r in rows])
    return load_ai4i(get_settings().data_dir / "raw" / "ai4i2020.csv")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = get_settings()
    with SessionLocal() as db:
        df = load_training_frame(db)
        result = train(df, settings.artifacts_dir)
        report = result.report
        db.execute(update(MLModel).values(is_active=False))
        for key, res in report["models"].items():
            if res["feature_set"] != "engineered":
                continue
            db.add(MLModel(
                name="Machine failure risk", version=report["version"], algorithm=res["algorithm"],
                artifact_path=str(result.artifact_path.relative_to(settings.artifacts_dir.parent.parent.parent)) if key == result.best_name else "",
                metrics={"cv": res["cv"], "test": res["test"], "test_at_0_5": res["test_at_0_5"]},
                params={"features": res["features"]}, decision_threshold=res["cv"]["threshold"],
                is_active=key == result.best_name,
            ))
        db.commit()
    print(f"\nSelected model: {result.best_name}")
    print(f"{'model':38} {'cv_f2':>7} {'test_prec':>9} {'test_rec':>8} {'test_f1':>7} {'roc_auc':>7} {'pr_auc':>7} thr")
    for key, res in report["models"].items():
        t = res["test"]
        print(f"{key:38} {res['cv']['f2']:7.3f} {t['precision']:9.3f} {t['recall']:8.3f} {t['f1']:7.3f} {t['roc_auc']:7.3f} {t['pr_auc']:7.3f} {t['threshold']:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

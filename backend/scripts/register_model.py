"""Register the committed model artefact (no retraining).

Reads app/ml/artifacts/failure_model_report.json and records the models in `ml_models`, marking the report's
selected model active. Does nothing if an active model already exists, unless --force is given.

Usage:  python -m scripts.register_model [--force]
"""
import argparse
import json
import logging
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.ml.registry import register_report
from app.models import MLModel


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Replace the active model registration")
    args = parser.parse_args()
    artifacts = get_settings().artifacts_dir
    report_path, model_path = artifacts / "failure_model_report.json", artifacts / "failure_model.joblib"
    if not model_path.exists() or not report_path.exists():
        logging.error("Missing %s or %s — train with `python -m scripts.train_model`.", model_path.name, report_path.name)
        return 1
    report = json.loads(report_path.read_text())
    with SessionLocal() as db:
        if not args.force and db.execute(select(MLModel.id).where(MLModel.is_active.is_(True))).first():
            logging.info("An active model is already registered; nothing to do.")
            return 0
        register_report(db, report, report["selected_model"])
        db.commit()
    logging.info("Registered %s (version %s) as the active model.", report["selected_model"], report["version"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

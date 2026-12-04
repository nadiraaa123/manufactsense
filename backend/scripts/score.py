"""Run failure-risk predictions, anomaly detection and status derivation.

Usage:  python -m scripts.score
"""
import json
import logging
import sys

from app.core.database import SessionLocal
from app.ml.inference.failure_predictor import get_predictor
from app.services.scoring_service import score_all


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    predictor = get_predictor()
    if predictor is None:
        logging.warning("No trained model found — run `python -m scripts.train_model` first. Running anomaly detection only.")
    with SessionLocal() as db:
        summary = score_all(db, predictor)
        db.commit()
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

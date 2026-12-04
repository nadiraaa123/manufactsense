"""Reusable inference wrapper around the persisted failure model."""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd

from app.core.config import get_settings
from app.ml.features import FEATURE_LABELS, FEATURE_UNITS, NUMERIC_RAW, OSF_LIMITS_BY_TYPE, build_features


@dataclass
class PredictionResult:
    probability: float
    risk_level: str
    contributing_factors: list[dict]
    recommended_action: str
    out_of_range_inputs: list[str]
    model_version: str
    threshold: float


def risk_level(probability: float, threshold: float) -> str:
    """High at/above the recall-oriented decision threshold; Medium from one third of it."""
    if probability >= threshold:
        return "high"
    if probability >= threshold / 3:
        return "medium"
    return "low"


class FailurePredictor:
    def __init__(self, artifact: dict):
        self.model = artifact["model"]
        clf = self.model.steps[-1][1]
        if hasattr(clf, "n_jobs"):
            clf.set_params(n_jobs=1)  # per-request inference: avoid process-pool overhead
        self.features: list[str] = artifact["features"]
        self.threshold: float = float(artifact["threshold"])
        self.algorithm: str = artifact["algorithm"]
        self.version: str = artifact["version"]
        self.training_ranges: dict = artifact["training_ranges"]
        self.medians: dict = artifact["baseline_medians"]

    @classmethod
    def load(cls, path: Path) -> "FailurePredictor":
        return cls(joblib.load(path))

    def predict_proba(self, raw: pd.DataFrame) -> list[float]:
        X = build_features(raw)[self.features]
        return [float(p) for p in self.model.predict_proba(X)[:, 1]]

    def explain(self, record: dict, base_probability: float) -> list[dict]:
        """Occlusion attribution: replace each measured input with its training median and measure the change.

        A positive impact means the actual value pushes risk *up* relative to a typical operating point.
        """
        return self.explain_batch([record], [base_probability])[0]

    def explain_batch(self, records: list[dict], base: list[float]) -> list[list[dict]]:
        variants = []
        for record in records:
            for col in NUMERIC_RAW:
                alt = dict(record)
                alt[col] = self.medians[col]
                variants.append(alt)
        alt_probs = self.predict_proba(pd.DataFrame(variants)) if variants else []
        out, k = [], 0
        for record, p in zip(records, base, strict=True):
            factors = []
            for col in NUMERIC_RAW:
                factors.append({
                    "feature": col, "label": FEATURE_LABELS[col], "value": round(float(record[col]), 2),
                    "typical_value": round(self.medians[col], 2), "unit": FEATURE_UNITS.get(col, ""),
                    "impact": round(p - alt_probs[k], 4),
                })
                k += 1
            out.append(sorted(factors, key=lambda f: abs(f["impact"]), reverse=True))
        return out

    def predict_many(self, records: list[dict]) -> list[PredictionResult]:
        if not records:
            return []
        raw = pd.DataFrame(records)
        probs = self.predict_proba(raw)
        feats = build_features(raw)
        explanations = self.explain_batch(records, probs)
        results = []
        for i, (record, prob, factors) in enumerate(zip(records, probs, explanations, strict=True)):
            row = feats.iloc[i]
            out_of_range = [c for c, (lo, hi) in self.training_ranges.items() if not lo <= row[c] <= hi]
            level = risk_level(prob, self.threshold)
            results.append(PredictionResult(prob, level, factors[:4], recommend_action(record, level, factors),
                                            out_of_range, self.version, self.threshold))
        return results

    def predict(self, record: dict) -> PredictionResult:
        return self.predict_many([record])[0]


def recommend_action(record: dict, level: str, factors: list[dict]) -> str:
    """Rule-based guidance grounded in the AI4I failure mechanisms (transparent, not generated)."""
    temp_diff = record["process_temperature_k"] - record["air_temperature_k"]
    power = record["torque_nm"] * record["rotational_speed_rpm"] * 2 * math.pi / 60
    strain = record["tool_wear_min"] * record["torque_nm"]
    limit = OSF_LIMITS_BY_TYPE.get(record["product_type"], 11000)
    notes = []
    if temp_diff < 9.0 and record["rotational_speed_rpm"] < 1450:
        notes.append(f"Inspect cooling and heat dissipation (temperature difference {temp_diff:.1f} K at {record['rotational_speed_rpm']} rpm)")
    if power > 8500 or power < 4000:
        notes.append(f"Check spindle load and drive — mechanical power {power:,.0f} W is near the edge of the normal window")
    if strain > 0.85 * limit:
        notes.append(f"Plan a tool change and review feed rates — wear × torque at {strain:,.0f} of a {limit:,} min·Nm limit")
    elif record["tool_wear_min"] >= 190:
        notes.append(f"Replace the cutting tool — {record['tool_wear_min']} min of wear is close to end of life")
    if level == "low":
        return "No action required beyond routine maintenance." + (" Watch: " + notes[0] + "." if notes else "")
    if not notes:
        top = factors[0]["label"].lower() if factors else "operating conditions"
        notes.append(f"Review recent {top} readings with the line supervisor")
    prefix = "Inspect before the next shift: " if level == "high" else "Schedule an inspection this week: "
    return prefix + "; ".join(notes) + "."


@lru_cache
def get_predictor() -> FailurePredictor | None:
    path = get_settings().artifacts_dir / "failure_model.joblib"
    return FailurePredictor.load(path) if path.exists() else None

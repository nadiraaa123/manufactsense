"""Train, compare and persist machine-failure classifiers on AI4I 2020.

Design decisions (see docs/ML_METHODOLOGY.md):
* Target: ``machine_failure``. The failure-mode flags (TWF/HDF/PWF/OSF/RNF) are excluded because they
  are components of the target (direct leakage). UDI and Product ID are identifiers and excluded.
* Split: stratified 80/20 hold-out test set, fixed seed. All model selection and threshold tuning use
  5-fold stratified cross-validation on the training portion only; the test set is used once.
* Imbalance (3.4% positives): class weighting rather than resampling.
* Threshold: chosen on out-of-fold training predictions to maximise F2 (recall weighted 2× precision),
  because a missed failure is costlier than an unnecessary inspection.
"""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    fbeta_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from app.ml.features import FEATURE_LABELS, MODEL_FEATURES, NUMERIC_RAW, build_features

log = logging.getLogger(__name__)
SEED = 42
TARGET = "machine_failure"


@dataclass
class TrainingResult:
    best_name: str
    artifact_path: Path
    report: dict


def candidate_models(pos_weight: float, n_trees: int = 400) -> dict[str, Pipeline]:
    return {
        "logistic_regression": Pipeline([
            ("scale", StandardScaler()),
            ("clf", LogisticRegression(class_weight="balanced", max_iter=2000, C=1.0, random_state=SEED)),
        ]),
        "random_forest": Pipeline([
            ("clf", RandomForestClassifier(n_estimators=n_trees, min_samples_leaf=2, class_weight="balanced_subsample",
                                           n_jobs=-1, random_state=SEED)),
        ]),
        "xgboost": Pipeline([
            ("clf", XGBClassifier(n_estimators=n_trees, max_depth=4, learning_rate=0.05, subsample=0.9, colsample_bytree=0.9,
                                  scale_pos_weight=pos_weight, eval_metric="aucpr", n_jobs=4, random_state=SEED)),
        ]),
    }


def metrics_at(y_true, proba, threshold: float) -> dict:
    pred = (proba >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, pred, labels=[0, 1]).ravel()
    return {
        "threshold": round(float(threshold), 4),
        "accuracy": round(accuracy_score(y_true, pred), 4),
        "precision": round(precision_score(y_true, pred, zero_division=0), 4),
        "recall": round(recall_score(y_true, pred, zero_division=0), 4),
        "f1": round(f1_score(y_true, pred, zero_division=0), 4),
        "f2": round(fbeta_score(y_true, pred, beta=2, zero_division=0), 4),
        "roc_auc": round(roc_auc_score(y_true, proba), 4),
        "pr_auc": round(average_precision_score(y_true, proba), 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def best_f2_threshold(y_true, proba) -> float:
    precision, recall, thresholds = precision_recall_curve(y_true, proba)
    f2 = (5 * precision * recall) / np.maximum(4 * precision + recall, 1e-12)
    idx = int(np.nanargmax(f2[:-1]))
    return float(thresholds[idx])


def curve_points(y_true, proba, n: int = 50) -> dict:
    fpr, tpr, _ = roc_curve(y_true, proba)
    prec, rec, _ = precision_recall_curve(y_true, proba)
    def thin(a, b):
        idx = np.linspace(0, len(a) - 1, min(n, len(a))).astype(int)
        return [[round(float(a[i]), 4), round(float(b[i]), 4)] for i in idx]
    return {"roc": thin(fpr, tpr), "pr": thin(rec, prec)}


def eda_summary(df: pd.DataFrame) -> dict:
    feats = build_features(df)
    summary = {
        "rows": int(len(df)),
        "failures": int(df[TARGET].sum()),
        "failure_rate": round(float(df[TARGET].mean()), 4),
        "missing_values": int(df.isna().sum().sum()),
        "duplicate_udi": int(df["udi"].duplicated().sum()),
        "type_distribution": df["product_type"].value_counts().to_dict(),
        "failure_rate_by_type": df.groupby("product_type")[TARGET].mean().round(4).to_dict(),
        "failure_modes": {m.upper(): int(df[m].sum()) for m in ["twf", "hdf", "pwf", "osf", "rnf"]},
        "rows_with_failure_but_no_mode": int((df[TARGET] & ~df[["twf", "hdf", "pwf", "osf", "rnf"]].any(axis=1)).sum()),
        "rows_with_mode_but_no_failure": int((~df[TARGET] & df[["twf", "hdf", "pwf", "osf", "rnf"]].any(axis=1)).sum()),
        "feature_stats": {},
        "outliers_iqr": {},
        "correlation_with_target": {},
    }
    for col in [c for c in MODEL_FEATURES if c != "type_code"]:
        s = feats[col]
        q1, q3 = s.quantile([0.25, 0.75])
        iqr = q3 - q1
        summary["outliers_iqr"][col] = int(((s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)).sum())
        summary["feature_stats"][col] = {
            "label": FEATURE_LABELS[col],
            "mean_no_failure": round(float(s[~df[TARGET]].mean()), 2),
            "mean_failure": round(float(s[df[TARGET]].mean()), 2),
            "min": round(float(s.min()), 2), "max": round(float(s.max()), 2),
        }
        summary["correlation_with_target"][col] = round(float(np.corrcoef(s, df[TARGET].astype(int))[0, 1]), 4)
    return summary


def train(df: pd.DataFrame, artifacts_dir: Path, dataset_label: str = "AI4I 2020", quick: bool = False) -> TrainingResult:
    """quick=True trains smaller ensembles on the engineered feature set only (used by tests)."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    df = df.copy()
    df[TARGET] = df[TARGET].astype(bool)
    X_all = build_features(df)
    y_all = df[TARGET].astype(int).to_numpy()
    X_train, X_test, y_train, y_test = train_test_split(X_all, y_all, test_size=0.2, stratify=y_all, random_state=SEED)
    pos_weight = float((y_train == 0).sum() / max((y_train == 1).sum(), 1))
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)

    results: dict[str, dict] = {}
    fitted: dict[str, Pipeline] = {}
    variants = [("engineered", MODEL_FEATURES)] + ([] if quick else [("raw_only", ["type_code", *NUMERIC_RAW])])
    for variant, columns in variants:
        for name, model in candidate_models(pos_weight, 50 if quick else 400).items():
            key = name if variant == "engineered" else f"{name}__raw_only"
            log.info("Cross-validating %s", key)
            oof = cross_val_predict(clone(model), X_train[columns], y_train, cv=cv, method="predict_proba")[:, 1]
            threshold = best_f2_threshold(y_train, oof)
            final = clone(model).fit(X_train[columns], y_train)
            test_proba = final.predict_proba(X_test[columns])[:, 1]
            results[key] = {
                "algorithm": name, "feature_set": variant, "features": columns,
                "cv": metrics_at(y_train, oof, threshold),
                "test": metrics_at(y_test, test_proba, threshold),
                "test_at_0_5": metrics_at(y_test, test_proba, 0.5),
                "curves": curve_points(y_test, test_proba),
            }
            fitted[key] = final

    # Selection uses CV only (never the test set): highest CV F2, PR-AUC as tie-breaker.
    engineered_keys = [k for k in results if results[k]["feature_set"] == "engineered"]
    best = max(engineered_keys, key=lambda k: (results[k]["cv"]["f2"], results[k]["cv"]["pr_auc"]))
    best_model = fitted[best]
    columns = results[best]["features"]
    perm = permutation_importance(best_model, X_test[columns], y_test, scoring="average_precision", n_repeats=3 if quick else 10,
                                  random_state=SEED, n_jobs=1)
    importance = sorted(
        [{"feature": c, "label": FEATURE_LABELS[c], "importance": round(float(m), 4), "std": round(float(s), 4)}
         for c, m, s in zip(columns, perm.importances_mean, perm.importances_std, strict=True)],
        key=lambda r: r["importance"], reverse=True)

    data_hash = hashlib.sha256(pd.util.hash_pandas_object(df.drop(columns=[], errors="ignore"), index=False).values.tobytes()).hexdigest()[:16]
    version = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
    training_ranges = {c: (float(X_train[c].min()), float(X_train[c].max())) for c in columns}
    medians = {c: float(X_train[c].median()) for c in NUMERIC_RAW}
    artifact = {
        "model": best_model, "algorithm": results[best]["algorithm"], "features": columns,
        "threshold": results[best]["cv"]["threshold"], "training_ranges": training_ranges,
        "baseline_medians": medians, "version": version,
    }
    artifact_path = artifacts_dir / "failure_model.joblib"
    joblib.dump(artifact, artifact_path)

    report = {
        "version": version,
        "trained_at": datetime.now(UTC).isoformat(),
        "dataset": {"name": dataset_label, "rows": int(len(df)), "sha": data_hash, "train_rows": int(len(y_train)),
                    "test_rows": int(len(y_test)), "train_failures": int(y_train.sum()), "test_failures": int(y_test.sum())},
        "split": {"method": "stratified hold-out 80/20 + 5-fold stratified CV on training portion", "seed": SEED},
        "excluded_columns": ["udi", "product_id", "twf", "hdf", "pwf", "osf", "rnf"],
        "selected_model": best,
        "selection_rule": "highest cross-validated F2 among engineered-feature models (tie-break: PR-AUC)",
        "models": results,
        "feature_importance": importance,
        "eda": eda_summary(df),
        "library_versions": {"scikit-learn": sklearn.__version__, "xgboost": xgboost.__version__, "pandas": pd.__version__},
        "caveats": [
            "AI4I 2020 is itself a synthetic dataset generated from documented failure rules; engineered physics features "
            "(temperature difference, power, strain) closely mirror those rules, so scores here overstate what to expect on real machines.",
            "Evaluation is on held-out AI4I rows only. Predictions for demo machines run on synthetic readings and are illustrative.",
            "Probabilities from tree ensembles are not calibrated; treat them as risk scores for ranking, not exact likelihoods.",
        ],
    }
    (artifacts_dir / "failure_model_report.json").write_text(json.dumps(report, indent=2, default=str))
    return TrainingResult(best_name=best, artifact_path=artifact_path, report=report)

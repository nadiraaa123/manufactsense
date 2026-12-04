"""ML tests: leakage controls, evaluation report, inference, explanations, anomaly detection."""
import numpy as np
import pandas as pd
import pytest

from app.ml import anomaly
from app.ml.features import MODEL_FEATURES, build_features
from app.ml.inference.failure_predictor import FailurePredictor, get_predictor, recommend_action, risk_level


def test_features_exclude_identifiers_and_failure_modes():
    for leak in ("udi", "product_id", "twf", "hdf", "pwf", "osf", "rnf", "machine_failure"):
        assert leak not in MODEL_FEATURES


def test_build_features_rejects_unknown_type():
    df = pd.DataFrame([{"product_type": "X", "air_temperature_k": 300, "process_temperature_k": 310,
                        "rotational_speed_rpm": 1500, "torque_nm": 40, "tool_wear_min": 10}])
    with pytest.raises(ValueError):
        build_features(df)


def test_risk_level_bands():
    assert risk_level(0.5, 0.4) == "high"
    assert risk_level(0.4, 0.4) == "high"
    assert risk_level(0.2, 0.4) == "medium"
    assert risk_level(0.1, 0.4) == "low"


def test_recommendation_rules_are_grounded():
    rec = recommend_action({"product_type": "L", "air_temperature_k": 300, "process_temperature_k": 308.3,
                            "rotational_speed_rpm": 1350, "torque_nm": 45, "tool_wear_min": 60}, "high", [])
    assert rec.startswith("Inspect before the next shift") and "cooling" in rec
    rec = recommend_action({"product_type": "L", "air_temperature_k": 300, "process_temperature_k": 310,
                            "rotational_speed_rpm": 1500, "torque_nm": 55, "tool_wear_min": 190}, "medium", [])
    assert "tool change" in rec


@pytest.fixture(scope="module")
def predictor(seeded_db) -> FailurePredictor:
    p = get_predictor()
    assert p is not None
    return p


def test_trained_model_report_is_real(predictor):
    import json

    from app.core.config import get_settings
    report = json.loads((get_settings().artifacts_dir / "failure_model_report.json").read_text())
    best = report["models"][report["selected_model"]]
    assert report["dataset"]["rows"] == 10000
    assert report["dataset"]["test_failures"] == 68  # stratified 20% of 339
    for k in ("precision", "recall", "f1", "roc_auc", "pr_auc", "confusion_matrix"):
        assert k in best["test"]
    cm = best["test"]["confusion_matrix"]
    assert cm["tp"] + cm["fn"] == 68 and sum(cm.values()) == 2000
    assert best["test"]["roc_auc"] > 0.9  # sanity: well above chance on held-out data
    assert 0 < predictor.threshold < 1


def test_predictor_separates_failure_regimes(predictor):
    healthy = {"product_type": "M", "air_temperature_k": 300.0, "process_temperature_k": 310.5, "rotational_speed_rpm": 1500,
               "torque_nm": 40.0, "tool_wear_min": 20}
    overstrain = {**healthy, "product_type": "L", "torque_nm": 62.0, "tool_wear_min": 215}
    low, high = predictor.predict(healthy), predictor.predict(overstrain)
    assert 0 <= low.probability <= 1 and 0 <= high.probability <= 1
    assert high.probability > low.probability
    assert low.risk_level == "low"
    assert len(high.contributing_factors) == 4
    assert {"feature", "label", "value", "typical_value", "impact"} <= set(high.contributing_factors[0])


def test_out_of_range_inputs_are_flagged(predictor):
    r = predictor.predict({"product_type": "M", "air_temperature_k": 330.0, "process_temperature_k": 340.0,
                           "rotational_speed_rpm": 1500, "torque_nm": 40.0, "tool_wear_min": 20})
    assert "air_temperature_k" in r.out_of_range_inputs


def test_isolation_forest_flags_injected_outlier():
    rng = np.random.default_rng(1)
    n = 400
    df = pd.DataFrame({"machine_id": np.repeat([1, 2], n // 2), "observed_at": pd.date_range("2026-01-01", periods=n, freq="h"),
                       "a": rng.normal(10, 1, n), "b": rng.normal(100, 5, n)})
    df.loc[17, ["a", "b"]] = [25, 160]
    found = anomaly.detect(df, {"a": "Metric A", "b": "Metric B"}, 0.01, lambda _: "production")
    assert 17 in set(found["row_index"])
    row = found[found.row_index == 17].iloc[0]
    assert row.severity == "high"
    assert "Metric A" in anomaly.explain(row.drivers, row.features, {"a": "Metric A", "b": "Metric B"})

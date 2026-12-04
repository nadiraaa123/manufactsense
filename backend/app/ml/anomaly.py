"""Isolation Forest anomaly detection over machine condition readings and daily operations.

Each machine is compared with its *own* baseline (robust z-scores using median/MAD), so machines with
different nominal speeds or outputs are not flagged simply for being different. The Isolation Forest
then scores how isolated a combination of deviations is. Severity combines the score with the largest
individual deviation so the explanation always names concrete measurements.

Limitations: unsupervised — anomalies are unusual, not necessarily faulty; contamination (expected
anomaly share) is an assumption; the baseline includes the anomalous period itself.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

SEED = 42

CONDITION_FEATURES = {
    "temp_diff_k": "Process − air temperature difference",
    "rotational_speed_rpm": "Rotational speed",
    "torque_nm": "Torque",
    "power_w": "Mechanical power",
}
OPERATIONS_LABELS = {
    "units_per_run_hour": "Output per run hour",
    "downtime_minutes": "Downtime minutes",
    "kwh_per_unit": "Energy per unit (kWh)",
    "idle_kwh_share": "Idle energy share",
    "defect_rate": "Defect rate",
}
# One Isolation Forest per operational domain, each over the measurements relevant to it.
OPERATIONS_DOMAINS = {
    "production": ["units_per_run_hour"],
    "downtime": ["downtime_minutes"],
    "energy": ["kwh_per_unit", "idle_kwh_share"],
    "quality": ["defect_rate", "units_per_run_hour"],
}


def robust_z(df: pd.DataFrame, group: str, cols: list[str]) -> pd.DataFrame:
    z = pd.DataFrame(index=df.index)
    for col in cols:
        med = df.groupby(group)[col].transform("median")
        mad = df.groupby(group)[col].transform(lambda s: (s - s.median()).abs().median())
        scale = (mad * 1.4826).replace(0, np.nan)
        fallback = df.groupby(group)[col].transform("std").replace(0, 1)
        z[col] = ((df[col] - med) / scale.fillna(fallback)).clip(-15, 15)
    return z


def _severity(score: float, max_abs_z: float) -> str:
    if max_abs_z >= 6 or score < -0.15:
        return "high"
    if max_abs_z >= 4:
        return "medium"
    return "low"


def detect(df: pd.DataFrame, features: dict, contamination: float, domain_of) -> pd.DataFrame:
    cols = list(features)
    z = robust_z(df, "machine_id", cols)
    model = IsolationForest(n_estimators=300, contamination=contamination, random_state=SEED)
    model.fit(z[cols])
    scores = model.decision_function(z[cols])
    flagged = model.predict(z[cols]) == -1
    rows = []
    for idx in np.where(flagged)[0]:
        zr = z.iloc[idx]
        top = zr.abs().sort_values(ascending=False)
        drivers = [c for c in top.index if abs(zr[c]) >= 2.5][:3] or [top.index[0]]
        rec = df.iloc[idx]
        rows.append({
            "row_index": int(df.index[idx]), "machine_id": int(rec["machine_id"]), "observed_at": rec["observed_at"],
            "anomaly_score": round(float(scores[idx]), 4), "severity": _severity(float(scores[idx]), float(top.iloc[0])),
            "domain": domain_of(drivers[0]),
            "features": {c: {"value": round(float(rec[c]), 3), "z": round(float(zr[c]), 2),
                             "baseline": round(float(df.loc[df["machine_id"] == rec["machine_id"], c].median()), 3)} for c in cols},
            "drivers": drivers,
        })
    return pd.DataFrame(rows)


RATE_FEATURES = {"idle_kwh_share", "defect_rate"}


def fmt_value(v: float, feature: str = "") -> str:
    """Human-readable number: rates as %, large values as integers, otherwise up to 2 decimals."""
    v = float(v)
    if feature in RATE_FEATURES:
        return f"{v:.1%}"
    if abs(v) < 10:
        return f"{v:,.2f}"
    if abs(v) >= 100:
        return f"{v:,.0f}"
    return f"{v:,.1f}"


def explain(drivers: list[str], feats: dict, labels: dict) -> str:
    parts = []
    for d in drivers:
        f = feats[d]
        direction = "above" if f["z"] > 0 else "below"
        parts.append(f"{labels[d]} {fmt_value(f['value'], d)} vs a typical {fmt_value(f['baseline'], d)} ({abs(f['z']):.1f} robust SD {direction} this machine's norm)")
    return "Deviation from this machine's normal pattern: " + "; ".join(parts) + "."


INVESTIGATION_STEPS = {
    "machine_condition": "Compare with the operator log for this shift, check coolant flow and spindle load, and confirm tool condition.",
    "production": "Check for micro-stops, material or staffing issues and compare cycle times with the standard.",
    "downtime": "Review the downtime reason codes and maintenance log for this day; confirm root cause was recorded.",
    "energy": "Check for equipment left running idle, compressed-air leaks or abnormal spindle load.",
    "quality": "Pull the inspection records, check tool wear and fixture setup, and quarantine suspect lots if needed.",
}

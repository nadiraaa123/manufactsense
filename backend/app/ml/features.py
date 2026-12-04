"""Feature engineering shared by training and inference (single source of truth)."""
import math

import numpy as np
import pandas as pd

RAW_INPUTS = ["product_type", "air_temperature_k", "process_temperature_k", "rotational_speed_rpm", "torque_nm", "tool_wear_min"]
NUMERIC_RAW = RAW_INPUTS[1:]
ENGINEERED = ["temp_diff_k", "power_w", "strain_min_nm"]
TYPE_ORDER = {"L": 0, "M": 1, "H": 2}
MODEL_FEATURES = ["type_code", *NUMERIC_RAW, *ENGINEERED]
OSF_LIMITS_BY_TYPE = {"L": 11000, "M": 12000, "H": 13000}

FEATURE_LABELS = {
    "product_type": "Product quality variant",
    "air_temperature_k": "Air temperature",
    "process_temperature_k": "Process temperature",
    "rotational_speed_rpm": "Rotational speed",
    "torque_nm": "Torque",
    "tool_wear_min": "Tool wear",
    "type_code": "Product quality variant",
    "temp_diff_k": "Process − air temperature difference",
    "power_w": "Mechanical power",
    "strain_min_nm": "Tool wear × torque (strain)",
}
FEATURE_UNITS = {"air_temperature_k": "K", "process_temperature_k": "K", "rotational_speed_rpm": "rpm", "torque_nm": "Nm",
                 "tool_wear_min": "min", "temp_diff_k": "K", "power_w": "W", "strain_min_nm": "min·Nm"}


def build_features(df: pd.DataFrame, engineered: bool = True) -> pd.DataFrame:
    """Return the model matrix. Input must contain RAW_INPUTS."""
    out = pd.DataFrame(index=df.index)
    out["type_code"] = df["product_type"].map(TYPE_ORDER).astype(float)
    for col in NUMERIC_RAW:
        out[col] = df[col].astype(float)
    if engineered:
        out["temp_diff_k"] = out["process_temperature_k"] - out["air_temperature_k"]
        out["power_w"] = out["torque_nm"] * out["rotational_speed_rpm"] * 2 * math.pi / 60
        out["strain_min_nm"] = out["tool_wear_min"] * out["torque_nm"]
    if out.isna().any().any():
        raise ValueError("Feature matrix contains missing values (check product_type is L/M/H)")
    return out


def clip_to_training_range(df: pd.DataFrame, ranges: dict[str, tuple[float, float]]) -> tuple[pd.DataFrame, list[str]]:
    """Flag (not silently alter) inputs outside the range seen in training."""
    flags = []
    for col, (lo, hi) in ranges.items():
        if col in df and ((df[col] < lo) | (df[col] > hi)).any():
            flags.append(col)
    return df, flags


def to_frame(record: dict) -> pd.DataFrame:
    return pd.DataFrame([{k: record[k] for k in RAW_INPUTS}])


def finite(x: float) -> float:
    return float(x) if np.isfinite(x) else 0.0

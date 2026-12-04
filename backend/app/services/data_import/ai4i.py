"""Loader for the public AI4I 2020 Predictive Maintenance dataset (UCI id 601, CC BY 4.0)."""
from pathlib import Path

import pandas as pd

# Canonical column names -> accepted header spellings (original UCI file and common variants).
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "udi": ("UDI", "udi"),
    "product_id": ("Product ID", "product_id", "Product_ID"),
    "product_type": ("Type", "type"),
    "air_temperature_k": ("Air temperature [K]", "air_temperature_k", "Air_temperature_K", "air_temp_k"),
    "process_temperature_k": ("Process temperature [K]", "process_temperature_k", "Process_temperature_K", "process_temp_k"),
    "rotational_speed_rpm": ("Rotational speed [rpm]", "rotational_speed_rpm", "Rotational_speed_rpm"),
    "torque_nm": ("Torque [Nm]", "torque_nm", "Torque_Nm"),
    "tool_wear_min": ("Tool wear [min]", "tool_wear_min", "Tool_wear_min"),
    "machine_failure": ("Machine failure", "machine_failure", "Machine_failure"),
    "twf": ("TWF", "twf"), "hdf": ("HDF", "hdf"), "pwf": ("PWF", "pwf"), "osf": ("OSF", "osf"), "rnf": ("RNF", "rnf"),
}

FEATURE_COLUMNS = ["air_temperature_k", "process_temperature_k", "rotational_speed_rpm", "torque_nm", "tool_wear_min"]
FAILURE_MODE_COLUMNS = ["twf", "hdf", "pwf", "osf", "rnf"]


def normalise_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=lambda c: str(c).strip().lstrip("﻿"))
    mapping = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in df.columns:
                mapping[alias] = canonical
                break
    missing = set(COLUMN_ALIASES) - set(mapping.values())
    if missing:
        raise ValueError(f"AI4I file is missing columns: {sorted(missing)}")
    return df.rename(columns=mapping)[list(COLUMN_ALIASES)]


def load_ai4i(path: Path) -> pd.DataFrame:
    df = normalise_columns(pd.read_csv(path))
    if df["udi"].duplicated().any():
        raise ValueError("AI4I file contains duplicate UDI values")
    if df[FEATURE_COLUMNS].isna().any().any():
        raise ValueError("AI4I file contains missing feature values")
    if not set(df["product_type"].unique()) <= {"L", "M", "H"}:
        raise ValueError("Unexpected product type values")
    for col in ["machine_failure", *FAILURE_MODE_COLUMNS]:
        df[col] = df[col].astype(int).astype(bool)
    return df.sort_values("udi").reset_index(drop=True)

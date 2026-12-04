"""Parse and validate uploaded CSV / Excel files against an EntitySchema."""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

import pandas as pd

from app.services.data_import.schemas import EntitySchema

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
MAX_ERRORS_REPORTED = 200


class FileFormatError(ValueError):
    pass


@dataclass
class ValidationReport:
    rows_total: int = 0
    valid_rows: list[dict] = field(default_factory=list)
    errors: list[dict] = field(default_factory=list)
    invalid_row_numbers: set[int] = field(default_factory=set)
    duplicate_rows: list[dict] = field(default_factory=list)
    missing_by_column: dict[str, int] = field(default_factory=dict)
    preview: list[dict] = field(default_factory=list)
    unknown_columns: list[str] = field(default_factory=list)


def read_table(filename: str, content: bytes) -> pd.DataFrame:
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise FileFormatError("Unsupported file type. Upload a .csv or .xlsx file.")
    try:
        if ext == ".csv":
            if b"\x00" in content[:4096]:
                raise FileFormatError("File does not look like a text CSV.")
            df = pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False, encoding="utf-8-sig")
        else:
            if not content.startswith(b"PK"):
                raise FileFormatError("File is not a valid .xlsx workbook.")
            df = pd.read_excel(io.BytesIO(content), dtype=str, keep_default_na=False, engine="openpyxl")
    except FileFormatError:
        raise
    except Exception as exc:  # pandas raises many parser-specific errors
        raise FileFormatError(f"Could not parse file: {exc.__class__.__name__}") from exc
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    return df


def _parse(value: str, col) -> tuple[object, str | None]:
    v = value.strip() if isinstance(value, str) else value
    if v in ("", None) or (isinstance(v, float) and pd.isna(v)):
        return None, ("is required" if col.required else None)
    try:
        if col.kind == "int":
            f = float(v)
            if not f.is_integer():
                return None, "must be a whole number"
            out: object = int(f)
        elif col.kind == "float":
            out = float(v)
        elif col.kind == "date":
            out = date.fromisoformat(str(v)[:10])
        elif col.kind == "datetime":
            dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            out = dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        elif col.kind == "choice":
            out = str(v).lower()
            if out not in col.choices:
                return None, f"must be one of {', '.join(col.choices)}"
        else:
            out = str(v)
            if len(out) > 255:
                return None, "is too long (max 255 characters)"
    except (ValueError, TypeError):
        return None, f"has an invalid {col.kind} value '{str(v)[:40]}'"
    if col.kind in ("int", "float"):
        if col.min is not None and out < col.min:
            return None, f"must be ≥ {col.min:g}"
        if col.max is not None and out > col.max:
            return None, f"must be ≤ {col.max:g}"
    return out, None


ROW_CHECKS = {
    "downtime_le_planned": (lambda r: r["downtime_minutes"] <= r["planned_minutes"], "downtime_minutes", "cannot exceed planned_minutes"),
    "good_le_actual": (lambda r: r["good_units"] <= r["actual_units"], "good_units", "cannot exceed actual_units"),
    "rework_le_defects": (lambda r: (r.get("reworked_units") or 0) <= r["actual_units"] - r["good_units"], "reworked_units",
                          "cannot exceed defective units (actual − good)"),
    "idle_le_total": (lambda r: (r.get("kwh_idle") or 0) <= r["kwh_total"], "kwh_idle", "cannot exceed kwh_total"),
    "end_after_start": (lambda r: r.get("ended_at") is None or r["ended_at"] >= r["started_at"], "ended_at", "must be after started_at"),
}


def validate(df: pd.DataFrame, schema: EntitySchema, machine_codes: set[str], product_skus: set[str],
             existing_keys: set[tuple]) -> ValidationReport:
    rep = ValidationReport(rows_total=len(df))
    missing_cols = [c.name for c in schema.columns if c.required and c.name not in df.columns]
    if missing_cols:
        raise FileFormatError(f"Missing required columns: {', '.join(missing_cols)}")
    rep.unknown_columns = [c for c in df.columns if c not in schema.column_names]
    rep.missing_by_column = {c.name: int((df[c.name].astype(str).str.strip() == "").sum()) if c.name in df.columns else len(df)
                             for c in schema.columns}
    seen: dict[tuple, int] = {}

    def error(row_no: int, column: str, message: str):
        rep.invalid_row_numbers.add(row_no)
        if len(rep.errors) < MAX_ERRORS_REPORTED:
            rep.errors.append({"row": row_no, "column": column, "message": f"{column} {message}" if column else message})

    for i, raw in enumerate(df.to_dict(orient="records")):
        row_no = i + 2  # header is row 1
        parsed, ok = {}, True
        for col in schema.columns:
            value, err = _parse(raw.get(col.name, ""), col)
            if err:
                error(row_no, col.name, err)
                ok = False
            parsed[col.name] = value
        if not ok:
            continue
        if parsed.get("machine_code") not in machine_codes:
            error(row_no, "machine_code", f"'{parsed.get('machine_code')}' does not match a known machine")
            continue
        if "product_sku" in parsed and parsed["product_sku"] not in product_skus:
            error(row_no, "product_sku", f"'{parsed['product_sku']}' does not match a known product")
            continue
        failed = False
        for check in schema.row_checks:
            fn, column, message = ROW_CHECKS[check]
            if not fn(parsed):
                error(row_no, column, message)
                failed = True
        if failed:
            continue
        key = tuple(parsed[k].isoformat() if hasattr(parsed[k], "isoformat") else parsed[k] for k in schema.unique_key)
        if key in seen:
            rep.duplicate_rows.append({"row": row_no, "reason": f"duplicate of row {seen[key]} in this file", "key": list(map(str, key))})
            continue
        if key in existing_keys:
            rep.duplicate_rows.append({"row": row_no, "reason": "already exists in the database", "key": list(map(str, key))})
            continue
        seen[key] = row_no
        rep.valid_rows.append(parsed)
    rep.preview = [{k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in r.items()} for r in rep.valid_rows[:20]]
    return rep


def to_json_rows(rows: list[dict]) -> list[dict]:
    return [{k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in r.items()} for r in rows]

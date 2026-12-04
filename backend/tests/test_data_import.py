"""Import validation unit tests (no database)."""
import pandas as pd
import pytest

from app.services.data_import.schemas import ENTITIES
from app.services.data_import.validator import FileFormatError, read_table, validate

GOOD = ("machine_code,product_sku,production_date,shift,planned_minutes,downtime_minutes,downtime_reason,target_units,actual_units,good_units\n"
        "A-01,HSG-100,2026-12-01,1,450,30,minor_stops,250,240,236\n")


def _run(csv: str, existing=frozenset()):
    df = read_table("f.csv", csv.encode())
    return validate(df, ENTITIES["production"], {"A-01", "B-02"}, {"HSG-100"}, set(existing))


def test_valid_row_passes():
    rep = _run(GOOD)
    assert len(rep.valid_rows) == 1 and not rep.errors
    assert rep.valid_rows[0]["shift"] == 1


def test_row_level_errors_are_reported_with_row_numbers():
    csv = GOOD + "A-01,HSG-100,2026-13-01,1,450,30,,250,240,236\n" + "A-01,HSG-100,2026-12-02,4,450,30,,250,240,236\n" \
          + "A-01,HSG-100,2026-12-03,1,450,500,,250,240,236\n" + "Z-99,HSG-100,2026-12-04,1,450,30,,250,240,236\n" \
          + "A-01,HSG-100,2026-12-05,1,450,30,,250,240,260\n" + "A-01,HSG-100,2026-12-06,1,,30,,250,240,236\n"
    rep = _run(csv)
    assert len(rep.valid_rows) == 1
    by_row: dict[int, dict] = {}
    for e in rep.errors:
        by_row.setdefault(e["row"], {"message": ""})["message"] += e["message"] + " | "
    assert "production_date" in by_row[3]["message"]
    assert "shift" in by_row[4]["message"]
    assert "cannot exceed planned" in by_row[5]["message"]
    assert "known machine" in by_row[6]["message"]
    assert "good_units" in by_row[7]["message"]
    assert "required" in by_row[8]["message"]
    assert rep.missing_by_column["planned_minutes"] == 1


def test_duplicates_in_file_and_database():
    csv = GOOD + GOOD.splitlines()[1] + "\n" + "B-02,HSG-100,2026-12-01,2,450,30,,250,240,236\n"
    rep = _run(csv, existing={("B-02", "2026-12-01", 2)})
    assert len(rep.valid_rows) == 1
    reasons = sorted(d["reason"] for d in rep.duplicate_rows)
    assert reasons == ["already exists in the database", "duplicate of row 2 in this file"]


def test_missing_required_column_rejected():
    with pytest.raises(FileFormatError, match="Missing required columns"):
        _run("machine_code,product_sku\nA-01,HSG-100\n")


def test_file_type_validation():
    with pytest.raises(FileFormatError):
        read_table("data.exe", b"MZ...")
    with pytest.raises(FileFormatError):
        read_table("data.xlsx", b"not a zip")
    with pytest.raises(FileFormatError):
        read_table("data.csv", b"\x00\x01\x02binary")


def test_xlsx_roundtrip(tmp_path):
    df = pd.read_csv(pd.io.common.StringIO(GOOD))
    path = tmp_path / "x.xlsx"
    df.to_excel(path, index=False)
    out = read_table("x.xlsx", path.read_bytes())
    assert list(out.columns)[:3] == ["machine_code", "product_sku", "production_date"]

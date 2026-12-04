"""Stage → review → commit workflow for uploaded data."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    DatasetImport,
    EnergyRecord,
    Machine,
    MachineReading,
    MaintenanceRecord,
    Product,
    ProductionRecord,
    QualityInspection,
)
from app.services.data_import.schemas import ENTITIES, EntitySchema
from app.services.data_import.validator import to_json_rows, validate


def existing_keys(db: Session, schema: EntitySchema, machine_by_id: dict[int, str]) -> set[tuple]:
    if schema.key == "production":
        rows = db.execute(select(ProductionRecord.machine_id, ProductionRecord.production_date, ProductionRecord.shift))
        return {(machine_by_id[m], d.isoformat(), s) for m, d, s in rows}
    if schema.key == "energy":
        rows = db.execute(select(EnergyRecord.machine_id, EnergyRecord.record_date, EnergyRecord.shift))
        return {(machine_by_id[m], d.isoformat(), s) for m, d, s in rows}
    if schema.key == "maintenance":
        rows = db.execute(select(MaintenanceRecord.machine_id, MaintenanceRecord.started_at, MaintenanceRecord.maintenance_type))
        return {(machine_by_id[m], t.isoformat(), k) for m, t, k in rows}
    if schema.key == "machine_readings":
        rows = db.execute(select(MachineReading.machine_id, MachineReading.recorded_at))
        return {(machine_by_id[m], t.isoformat()) for m, t in rows}
    return set()


def stage_import(db: Session, user_id: int, entity: str, filename: str, df) -> DatasetImport:
    schema = ENTITIES[entity]
    machines = dict(db.execute(select(Machine.code, Machine.id)).all())
    machine_by_id = {v: k for k, v in machines.items()}
    skus = set(db.execute(select(Product.sku)).scalars())
    report = validate(df, schema, set(machines), skus, existing_keys(db, schema, machine_by_id))
    imp = DatasetImport(
        user_id=user_id, entity=entity, filename=filename[:255],
        status="validated" if report.valid_rows else "rejected",
        rows_total=report.rows_total, rows_valid=len(report.valid_rows), rows_invalid=len(report.invalid_row_numbers),
        rows_duplicate=len(report.duplicate_rows), errors=report.errors,
        staged_payload=to_json_rows(report.valid_rows) if report.valid_rows else None,
        message=None if report.valid_rows else "No valid new rows to import.",
    )
    db.add(imp)
    db.commit()
    imp._report = report  # transient, for the response
    return imp


def _dt(v: str) -> datetime:
    return datetime.fromisoformat(v)


def commit_import(db: Session, imp: DatasetImport) -> int:
    if imp.status != "validated" or not imp.staged_payload:
        raise ValueError("Only validated imports with staged rows can be committed")
    machines = dict(db.execute(select(Machine.code, Machine.id)).all())
    products = dict(db.execute(select(Product.sku, Product.id)).all())
    rows = imp.staged_payload
    n = 0
    with db.begin_nested():
        for r in rows:
            mid = machines[r["machine_code"]]
            if imp.entity == "production":
                rec = ProductionRecord(machine_id=mid, product_id=products[r["product_sku"]], production_date=date.fromisoformat(r["production_date"]),
                                       shift=r["shift"], planned_minutes=r["planned_minutes"], downtime_minutes=r["downtime_minutes"],
                                       downtime_reason=r.get("downtime_reason"), target_units=r["target_units"],
                                       actual_units=r["actual_units"], good_units=r["good_units"], source="import")
                db.add(rec)
                db.flush()
                db.add(QualityInspection(production_record_id=rec.id, inspected_units=r["actual_units"],
                                         defective_units=r["actual_units"] - r["good_units"], reworked_units=r.get("reworked_units") or 0,
                                         source="import"))
            elif imp.entity == "energy":
                db.add(EnergyRecord(machine_id=mid, record_date=date.fromisoformat(r["record_date"]), shift=r["shift"], kwh_total=r["kwh_total"],
                                    kwh_idle=r.get("kwh_idle") or 0, peak_kw=r["peak_kw"], source="import"))
            elif imp.entity == "maintenance":
                db.add(MaintenanceRecord(machine_id=mid, maintenance_type=r["maintenance_type"], started_at=_dt(r["started_at"]),
                                         ended_at=_dt(r["ended_at"]) if r.get("ended_at") else None, downtime_minutes=r["downtime_minutes"],
                                         description=r["description"], technician=r.get("technician"), cost=r.get("cost"), source="import"))
            elif imp.entity == "machine_readings":
                db.add(MachineReading(machine_id=mid, recorded_at=_dt(r["recorded_at"]), air_temperature_k=r["air_temperature_k"],
                                      process_temperature_k=r["process_temperature_k"], rotational_speed_rpm=r["rotational_speed_rpm"],
                                      torque_nm=r["torque_nm"], tool_wear_min=r["tool_wear_min"], source="import"))
            n += 1
    imp.status, imp.rows_inserted, imp.staged_payload = "committed", n, None
    imp.message = f"{n} rows inserted."
    db.commit()
    return n

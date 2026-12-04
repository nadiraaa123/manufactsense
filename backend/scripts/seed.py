"""Populate the database with reference data, the AI4I dataset and synthetic operations.

Usage:  python -m scripts.seed [--reset] [--seed 42]
"""
import argparse
import logging
import sys
import time

from sqlalchemy import insert, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.data_generation import plant_config as cfg
from app.data_generation.synthetic import generate
from app.models import (
    EnergyRecord,
    Facility,
    Machine,
    MachineEvent,
    MachineReading,
    MaintenanceRecord,
    Organization,
    Product,
    ProductionLine,
    ProductionRecord,
    QualityDefect,
    QualityInspection,
    SourceObservation,
    User,
)
from app.services.data_import.ai4i import load_ai4i

log = logging.getLogger("seed")

DEMO_USERS = [
    ("admin@manusense.demo", "Avery Admin", "admin"),
    ("analyst@manusense.demo", "Jordan Analyst", "analyst"),
    ("viewer@manusense.demo", "Riley Viewer", "viewer"),
]
# Public demo credential for local use. Set DEMO_USER_PASSWORD before seeding any shared/hosted copy.
DEMO_PASSWORD = get_settings().demo_user_password or "ManuSense!2026"

TABLES_IN_DELETE_ORDER = [
    "notifications", "predictions", "anomaly_events", "ml_models", "dataset_imports", "quality_defects",
    "quality_inspections", "production_records", "energy_records", "machine_readings", "maintenance_records",
    "machine_events", "machines", "products", "production_lines", "users", "facilities", "organizations",
    "ai4i_observations",
]


def reset(db: Session) -> None:
    db.execute(text(f"TRUNCATE {', '.join(TABLES_IN_DELETE_ORDER)} RESTART IDENTITY CASCADE"))
    db.commit()


def chunked_insert(db: Session, model, rows: list[dict], size: int = 5000) -> None:
    for i in range(0, len(rows), size):
        db.execute(insert(model), rows[i:i + size])


def seed_reference(db: Session) -> dict:
    org = Organization(name=cfg.ORG_NAME, is_demo=True)
    db.add(org)
    db.flush()
    facility = Facility(organization_id=org.id, **cfg.FACILITY)
    db.add(facility)
    db.flush()
    lines = {}
    for line in cfg.LINES:
        obj = ProductionLine(facility_id=facility.id, **line)
        db.add(obj)
        db.flush()
        lines[line["code"]] = obj.id
    machines = {}
    for spec in cfg.MACHINES:
        obj = Machine(line_id=lines[spec.line], code=spec.code, name=spec.name, machine_type=spec.machine_type,
                      quality_variant=spec.variant, manufacturer=spec.manufacturer, commissioned_on=spec.commissioned,
                      ideal_cycle_time_sec=spec.cycle_sec, rated_power_kw=spec.rated_kw, status="normal")
        db.add(obj)
        db.flush()
        machines[spec.code] = obj.id
    products = {}
    for p in cfg.PRODUCTS:
        obj = Product(**p)
        db.add(obj)
        db.flush()
        products[p["sku"]] = obj.id
    for email, name, role in DEMO_USERS:
        db.add(User(organization_id=org.id, email=email, full_name=name, role=role, hashed_password=hash_password(DEMO_PASSWORD)))
    db.flush()
    return {"org": org.id, "facility": facility.id, "lines": lines, "machines": machines, "products": products}


def seed_ai4i(db: Session) -> int:
    path = get_settings().data_dir / "raw" / "ai4i2020.csv"
    if not path.exists():
        log.warning("AI4I file not found at %s — skipping. See README for download instructions.", path)
        return 0
    df = load_ai4i(path)
    chunked_insert(db, SourceObservation, df.to_dict(orient="records"))
    return len(df)


def seed_synthetic(db: Session, ids: dict, seed: int) -> dict:
    data = generate(seed=seed)
    m, p = ids["machines"], ids["products"]

    prod_rows = [{**{k: v for k, v in r.items() if k not in ("machine", "product")}, "machine_id": m[r["machine"]],
                  "product_id": p[r["product"]]} for r in data.production]
    result = db.execute(insert(ProductionRecord).returning(ProductionRecord.id, sort_by_parameter_order=True), prod_rows)
    prod_ids = [row[0] for row in result]

    insp_rows = [{"production_record_id": pid, "inspected_units": i["inspected_units"], "defective_units": i["defective_units"],
                  "reworked_units": i["reworked_units"], "inspector": i["inspector"], "source": "synthetic"}
                 for pid, i in zip(prod_ids, data.inspections, strict=True) if i["inspected_units"] > 0]
    with_defects = [i for i in data.inspections if i["inspected_units"] > 0]
    result = db.execute(insert(QualityInspection).returning(QualityInspection.id, sort_by_parameter_order=True), insp_rows)
    insp_ids = [row[0] for row in result]
    defect_rows = [{"inspection_id": iid, "category": cat, "quantity": qty}
                   for iid, i in zip(insp_ids, with_defects, strict=True) for cat, qty in i["defects"].items()]
    chunked_insert(db, QualityDefect, defect_rows)

    def with_machine(rows):
        return [{**{k: v for k, v in r.items() if k != "machine"}, "machine_id": m[r["machine"]]} for r in rows]

    chunked_insert(db, EnergyRecord, with_machine(data.energy))
    chunked_insert(db, MachineReading, with_machine(data.readings))
    chunked_insert(db, MaintenanceRecord, with_machine(data.maintenance))
    chunked_insert(db, MachineEvent, with_machine(data.events))
    for code, hours in data.operating_hours.items():
        db.execute(Machine.__table__.update().where(Machine.id == m[code]).values(operating_hours=hours))
    # Open maintenance at period end => machine is under maintenance.
    open_jobs = db.execute(select(MaintenanceRecord.machine_id).where(MaintenanceRecord.ended_at.is_(None))).scalars().all()
    for mid in open_jobs:
        db.execute(Machine.__table__.update().where(Machine.id == mid).values(status="maintenance"))
    return {"production": len(prod_rows), "inspections": len(insp_rows), "defects": len(defect_rows),
            "energy": len(data.energy), "readings": len(data.readings), "maintenance": len(data.maintenance),
            "events": len(data.events)}


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="Truncate all tables first")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    t0 = time.time()
    with SessionLocal() as db:
        if args.reset:
            reset(db)
        elif db.execute(select(Organization.id)).first():
            log.error("Database already seeded. Use --reset to rebuild.")
            return 1
        ids = seed_reference(db)
        n_ai4i = seed_ai4i(db)
        counts = seed_synthetic(db, ids, args.seed)
        db.commit()
    log.info("AI4I observations: %s", n_ai4i)
    log.info("Synthetic records: %s", counts)
    log.info("Demo users: %s (password: %s)", ", ".join(u[0] for u in DEMO_USERS),
             "from DEMO_USER_PASSWORD" if get_settings().demo_user_password else DEMO_PASSWORD)
    log.info("Done in %.1fs", time.time() - t0)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Production, OEE and loss analytics computed from production_records.

OEE definition (documented in docs/ARCHITECTURE.md):
* Planned production time = shift length − planned break (450 min per shift).
* Availability = run time / planned production time, run time = planned − downtime.
* Performance  = (ideal cycle time × total units) / run time.
* Quality      = good units / total units (first-pass good; reworked units count as defects).
* OEE          = Availability × Performance × Quality.
Ratios are computed from summed components over the selection (not averages of per-shift ratios).
"""
from __future__ import annotations


from sqlalchemy import Select, and_, func, literal, select
from sqlalchemy.orm import Session

from app.models import EnergyRecord, Machine, Product, ProductionLine, ProductionRecord
from app.services.analytics.filters import AnalyticsFilter

PR = ProductionRecord


def apply_filter(stmt: Select, f: AnalyticsFilter) -> Select:
    stmt = stmt.where(PR.production_date.between(f.start, f.end))
    if f.machine_id:
        stmt = stmt.where(PR.machine_id == f.machine_id)
    if f.line_id:
        stmt = stmt.where(Machine.line_id == f.line_id)
    if f.shift:
        stmt = stmt.where(PR.shift == f.shift)
    if f.category:
        stmt = stmt.where(Product.category == f.category)
    return stmt


def _measures():
    return [
        func.coalesce(func.sum(PR.planned_minutes), 0).label("planned"),
        func.coalesce(func.sum(PR.downtime_minutes), 0).label("downtime"),
        func.coalesce(func.sum(PR.target_units), 0).label("target"),
        func.coalesce(func.sum(PR.actual_units), 0).label("actual"),
        func.coalesce(func.sum(PR.good_units), 0).label("good"),
        func.coalesce(func.sum(PR.actual_units * Machine.ideal_cycle_time_sec / 60.0), 0).label("ideal_minutes"),
        func.count(PR.id).label("records"),
    ]


def _base(*cols) -> Select:
    return select(*cols).select_from(PR).join(Machine, Machine.id == PR.machine_id).join(Product, Product.id == PR.product_id)


def derive(row) -> dict:
    planned, downtime = float(row.planned), float(row.downtime)
    actual, good, target = int(row.actual), int(row.good), int(row.target)
    run = planned - downtime
    availability = run / planned if planned else None
    performance = float(row.ideal_minutes) / run if run else None
    quality = good / actual if actual else None
    oee = availability * performance * quality if None not in (availability, performance, quality) else None
    return {
        "planned_minutes": planned, "downtime_minutes": downtime, "run_minutes": run,
        "target_units": target, "actual_units": actual, "good_units": good, "defective_units": actual - good,
        "target_achievement": actual / target if target else None,
        "availability": availability, "performance": performance, "quality": quality, "oee": oee,
        "defect_rate": (actual - good) / actual if actual else None,
        "records": int(row.records),
    }


def kpis(db: Session, f: AnalyticsFilter) -> dict:
    row = db.execute(apply_filter(_base(*_measures()), f)).one()
    result = derive(row)
    result["energy_kwh"] = energy_total(db, f)
    result["energy_per_unit_kwh"] = result["energy_kwh"] / result["actual_units"] if result["actual_units"] else None
    return result


def energy_total(db: Session, f: AnalyticsFilter) -> float:
    stmt = (select(func.coalesce(func.sum(EnergyRecord.kwh_total), 0)).select_from(PR)
            .join(Machine, Machine.id == PR.machine_id).join(Product, Product.id == PR.product_id)
            .join(EnergyRecord, and_(EnergyRecord.machine_id == PR.machine_id, EnergyRecord.record_date == PR.production_date,
                                     EnergyRecord.shift == PR.shift)))
    return float(db.execute(apply_filter(stmt, f)).scalar())


def timeseries(db: Session, f: AnalyticsFilter, grain: str = "day") -> list[dict]:
    bucket = PR.production_date if grain == "day" else func.date_trunc(grain, PR.production_date).cast(PR.production_date.type)
    stmt = apply_filter(_base(bucket.label("bucket"), *_measures()), f).group_by(bucket).order_by(bucket)
    return [{"date": r.bucket.isoformat(), **derive(r)} for r in db.execute(stmt)]


DIMENSIONS = {
    "machine": (Machine.id, Machine.code, Machine.name),
    "line": (ProductionLine.id, ProductionLine.code, ProductionLine.name),
    "shift": (PR.shift, PR.shift, PR.shift),
    "category": (Product.category, Product.category, Product.category),
    "product": (Product.id, Product.sku, Product.name),
}


def breakdown(db: Session, f: AnalyticsFilter, by: str) -> list[dict]:
    if by not in DIMENSIONS:
        raise ValueError(f"Unsupported dimension: {by}")
    key, code, name = DIMENSIONS[by]
    stmt = _base(key.label("key"), code.label("code"), name.label("name"), *_measures())
    if by == "line":
        stmt = stmt.join(ProductionLine, ProductionLine.id == Machine.line_id)
    stmt = apply_filter(stmt, f).group_by(key, code, name).order_by(code)
    rows = []
    for r in db.execute(stmt):
        label = f"Shift {r.code}" if by == "shift" else (r.code if by == "category" else f"{r.code} — {r.name}" if by != "line" else r.name)
        rows.append({"key": str(r.key), "code": str(r.code), "label": label, **derive(r)})
    return rows


def downtime_losses(db: Session, f: AnalyticsFilter) -> list[dict]:
    reason = func.coalesce(PR.downtime_reason, literal("unspecified"))
    stmt = apply_filter(_base(reason.label("reason"), func.sum(PR.downtime_minutes).label("minutes"),
                              func.count(PR.id).label("shifts")), f).where(PR.downtime_minutes > 0).group_by(reason)
    rows = [{"reason": r.reason, "minutes": int(r.minutes), "shifts": int(r.shifts)} for r in db.execute(stmt)]
    total = sum(r["minutes"] for r in rows) or 1
    for r in rows:
        r["share"] = r["minutes"] / total
    return sorted(rows, key=lambda r: r["minutes"], reverse=True)


def loss_waterfall(k: dict) -> list[dict]:
    """Convert OEE components into unit-equivalent losses against ideal output over planned time."""
    if not k["planned_minutes"] or k["actual_units"] == 0 or not k["performance"]:
        return []
    ideal_rate = k["actual_units"] / (k["run_minutes"] * k["performance"])  # units per minute at ideal cycle
    ideal_units = k["planned_minutes"] * ideal_rate
    availability_loss = k["downtime_minutes"] * ideal_rate
    performance_loss = k["run_minutes"] * ideal_rate - k["actual_units"]
    quality_loss = k["defective_units"]
    return [
        {"stage": "Ideal output (planned time)", "units": round(ideal_units)},
        {"stage": "Availability loss (downtime)", "units": -round(availability_loss)},
        {"stage": "Performance loss (slow cycles, micro-stops)", "units": -round(performance_loss)},
        {"stage": "Quality loss (defects)", "units": -round(quality_loss)},
        {"stage": "Good output", "units": k["good_units"]},
    ]


def pct_change(current: float | None, previous: float | None) -> float | None:
    if current is None or previous in (None, 0):
        return None
    return (current - previous) / abs(previous)


def compare(current: dict, previous: dict, keys: list[str]) -> dict:
    return {k: {"current": current.get(k), "previous": previous.get(k), "change": pct_change(current.get(k), previous.get(k))}
            for k in keys}


def interpret(current: dict, previous: dict, f: AnalyticsFilter) -> list[str]:
    """Plain-language statements derived strictly from the computed figures."""
    notes = []
    if current["records"] == 0:
        return ["No production records match the selected filters."]
    ta = current["target_achievement"]
    if ta is not None:
        notes.append(f"Output reached {ta:.1%} of target ({current['actual_units']:,} of {current['target_units']:,} units).")
    if previous["records"] and current["oee"] is not None and previous["oee"] is not None:
        diff = (current["oee"] - previous["oee"]) * 100
        direction = "up" if diff > 0 else "down"
        if abs(diff) >= 0.5:
            comps = {c: (current[c] - previous[c]) * 100 for c in ("availability", "performance", "quality")}
            driver = min(comps, key=comps.get) if diff < 0 else max(comps, key=comps.get)
            notes.append(f"OEE is {direction} {abs(diff):.1f} points versus the previous {f.days} days, driven mainly by "
                         f"{driver} ({comps[driver]:+.1f} points).")
        else:
            notes.append(f"OEE is stable versus the previous {f.days} days ({current['oee']:.1%}).")
    if current["availability"] is not None and current["availability"] < 0.93:
        notes.append(f"Availability of {current['availability']:.1%} is the largest OEE drag — review downtime causes below.")
    return notes

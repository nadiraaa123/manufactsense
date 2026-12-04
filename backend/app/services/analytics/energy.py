"""Energy analytics. Energy records are synthetic estimates; cost uses the facility tariff assumption."""
from __future__ import annotations

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models import EnergyRecord, Facility, Machine, Product, ProductionLine, ProductionRecord
from app.services.analytics.filters import AnalyticsFilter
from app.services.analytics.production import apply_filter

PR, ER = ProductionRecord, EnergyRecord


def tariff(db: Session) -> tuple[float, str]:
    fac = db.execute(select(Facility).order_by(Facility.id)).scalars().first()
    return (float(fac.electricity_price_per_kwh), fac.currency) if fac else (0.15, "USD")


def _base(*cols):
    return (select(*cols).select_from(PR).join(Machine, Machine.id == PR.machine_id).join(Product, Product.id == PR.product_id)
            .join(ER, and_(ER.machine_id == PR.machine_id, ER.record_date == PR.production_date, ER.shift == PR.shift)))


def _measures():
    return [func.coalesce(func.sum(ER.kwh_total), 0).label("kwh"), func.coalesce(func.sum(ER.kwh_idle), 0).label("idle"),
            func.coalesce(func.max(ER.peak_kw), 0).label("peak"), func.coalesce(func.sum(PR.actual_units), 0).label("units")]


def _derive(r, price: float) -> dict:
    kwh, idle, units = float(r.kwh), float(r.idle), int(r.units)
    return {"kwh_total": kwh, "kwh_idle": idle, "kwh_productive": kwh - idle, "idle_share": idle / kwh if kwh else None,
            "peak_kw": float(r.peak), "units": units, "kwh_per_unit": kwh / units if units else None,
            "estimated_cost": kwh * price, "cost_per_unit": kwh * price / units if units else None}


def summary(db: Session, f: AnalyticsFilter) -> dict:
    price, currency = tariff(db)
    data = _derive(db.execute(apply_filter(_base(*_measures()), f)).one(), price)
    return {**data, "price_per_kwh": price, "currency": currency}


def trend(db: Session, f: AnalyticsFilter) -> list[dict]:
    price, _ = tariff(db)
    stmt = apply_filter(_base(PR.production_date.label("d"), *_measures()), f).group_by(PR.production_date).order_by(PR.production_date)
    return [{"date": r.d.isoformat(), **_derive(r, price)} for r in db.execute(stmt)]


def by_dimension(db: Session, f: AnalyticsFilter, by: str) -> list[dict]:
    price, _ = tariff(db)
    if by == "machine":
        stmt = _base(Machine.code.label("key"), func.concat(Machine.code, " — ", Machine.name).label("label"),
                     Machine.rated_power_kw.label("rated"), *_measures())
        group = [Machine.code, Machine.name, Machine.rated_power_kw]
    elif by == "line":
        stmt = _base(ProductionLine.code.label("key"), ProductionLine.name.label("label"), *_measures()).join(
            ProductionLine, ProductionLine.id == Machine.line_id)
        group = [ProductionLine.code, ProductionLine.name]
    elif by == "shift":
        stmt = _base(PR.shift.label("key"), func.concat("Shift ", PR.shift).label("label"), *_measures())
        group = [PR.shift]
    else:
        raise ValueError(f"Unsupported dimension: {by}")
    rows = db.execute(apply_filter(stmt, f).group_by(*group).order_by(group[0])).all()
    return [{"key": str(r.key), "label": r.label, **_derive(r, price)} for r in rows]

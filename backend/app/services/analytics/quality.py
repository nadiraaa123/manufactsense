"""Quality analytics from quality_inspections / quality_defects (joined to production for filtering)."""
from __future__ import annotations

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models import Machine, Product, ProductionLine, ProductionRecord, QualityDefect, QualityInspection
from app.services.analytics.filters import AnalyticsFilter
from app.services.analytics.production import apply_filter

PR, QI, QD = ProductionRecord, QualityInspection, QualityDefect


def _base(*cols) -> Select:
    return (select(*cols).select_from(QI).join(PR, PR.id == QI.production_record_id)
            .join(Machine, Machine.id == PR.machine_id).join(Product, Product.id == PR.product_id))


def _measures():
    return [func.coalesce(func.sum(QI.inspected_units), 0).label("inspected"),
            func.coalesce(func.sum(QI.defective_units), 0).label("defective"),
            func.coalesce(func.sum(QI.reworked_units), 0).label("reworked")]


def _derive(r) -> dict:
    inspected, defective, reworked = int(r.inspected), int(r.defective), int(r.reworked)
    return {"inspected_units": inspected, "defective_units": defective, "reworked_units": reworked,
            "scrapped_units": defective - reworked,
            "defect_rate": defective / inspected if inspected else None,
            "first_pass_yield": (inspected - defective) / inspected if inspected else None,
            "final_yield": (inspected - defective + reworked) / inspected if inspected else None}


def summary(db: Session, f: AnalyticsFilter) -> dict:
    return _derive(db.execute(apply_filter(_base(*_measures()), f)).one())


def trend(db: Session, f: AnalyticsFilter, grain: str = "day") -> list[dict]:
    bucket = PR.production_date if grain == "day" else func.date_trunc(grain, PR.production_date).cast(PR.production_date.type)
    stmt = apply_filter(_base(bucket.label("bucket"), *_measures()), f).group_by(bucket).order_by(bucket)
    return [{"date": r.bucket.isoformat(), **_derive(r)} for r in db.execute(stmt)]


def by_dimension(db: Session, f: AnalyticsFilter, by: str) -> list[dict]:
    if by == "machine":
        key, label = Machine.code, func.concat(Machine.code, " — ", Machine.name)
        stmt = _base(key.label("key"), label.label("label"), *_measures())
    elif by == "line":
        key, label = ProductionLine.code, ProductionLine.name
        stmt = _base(key.label("key"), label.label("label"), *_measures()).join(ProductionLine, ProductionLine.id == Machine.line_id)
    elif by == "shift":
        stmt = _base(PR.shift.label("key"), func.concat("Shift ", PR.shift).label("label"), *_measures())
        key, label = PR.shift, None
    elif by == "category":
        key, label = Product.category, Product.category
        stmt = _base(key.label("key"), label.label("label"), *_measures())
    else:
        raise ValueError(f"Unsupported dimension: {by}")
    group = [key] + ([label] if label is not None else [])
    stmt = apply_filter(stmt, f).group_by(*group).order_by(key)
    return [{"key": str(r.key), "label": r.label, **_derive(r)} for r in db.execute(stmt)]


def defect_categories(db: Session, f: AnalyticsFilter) -> list[dict]:
    stmt = (select(QD.category, func.sum(QD.quantity).label("qty")).select_from(QD)
            .join(QI, QI.id == QD.inspection_id).join(PR, PR.id == QI.production_record_id)
            .join(Machine, Machine.id == PR.machine_id).join(Product, Product.id == PR.product_id))
    stmt = apply_filter(stmt, f).group_by(QD.category).order_by(func.sum(QD.quantity).desc())
    rows = [{"category": r.category, "quantity": int(r.qty)} for r in db.execute(stmt)]
    total = sum(r["quantity"] for r in rows) or 1
    cumulative = 0
    for r in rows:
        cumulative += r["quantity"]
        r["share"] = r["quantity"] / total
        r["cumulative_share"] = cumulative / total
    return rows


def insights(db: Session, f: AnalyticsFilter) -> list[dict]:
    """Period-over-period statements per line and machine, each backed by the numbers it quotes."""
    out = []
    prev = f.previous()
    for by in ("line", "machine"):
        cur_rows = {r["key"]: r for r in by_dimension(db, f, by)}
        prev_rows = {r["key"]: r for r in by_dimension(db, prev, by)}
        for key, cur in cur_rows.items():
            p = prev_rows.get(key)
            if not p or cur["defect_rate"] is None or p["defect_rate"] is None or cur["inspected_units"] < 200:
                continue
            delta = cur["defect_rate"] - p["defect_rate"]
            rel = delta / p["defect_rate"] if p["defect_rate"] else 0
            if abs(delta) >= 0.002 and abs(rel) >= 0.15:
                word = "higher" if delta > 0 else "lower"
                out.append({
                    "severity": "warning" if delta > 0 else "positive", "scope": by, "key": key,
                    "text": f"{cur['label']} recorded a {word} defect rate than the previous {f.days}-day period: "
                            f"{cur['defect_rate']:.2%} vs {p['defect_rate']:.2%}.",
                    "current": cur["defect_rate"], "previous": p["defect_rate"],
                })
    cats = defect_categories(db, f)
    if cats:
        top = cats[0]
        out.append({"severity": "info", "scope": "category", "key": top["category"],
                    "text": f"'{top['category'].replace('_', ' ').title()}' is the most common defect category ({top['share']:.0%} of recorded defects).",
                    "current": top["share"], "previous": None})
    return sorted(out, key=lambda i: {"warning": 0, "info": 1, "positive": 2}[i["severity"]])

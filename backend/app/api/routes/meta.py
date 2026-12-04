from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.dependencies import CurrentUser, DbSession
from app.models import Facility, Machine, Organization, Product, ProductionLine, SourceObservation
from app.services.analytics.filters import data_range

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("/context", summary="Organization, facilities, lines, machines, products and available data range")
def context(db: DbSession, user: CurrentUser) -> dict:
    org = db.get(Organization, user.organization_id)
    facilities = db.execute(select(Facility).where(Facility.organization_id == user.organization_id)).scalars().all()
    lines = db.execute(select(ProductionLine).order_by(ProductionLine.code)).scalars().all()
    machines = db.execute(select(Machine).order_by(Machine.code)).scalars().all()
    categories = db.execute(select(Product.category).distinct().order_by(Product.category)).scalars().all()
    lo, hi = data_range(db)
    ai4i_rows = db.execute(select(func.count()).select_from(SourceObservation)).scalar()
    return {
        "organization": {"id": org.id, "name": org.name, "is_demo": org.is_demo} if org else None,
        "facilities": [{"id": f.id, "code": f.code, "name": f.name, "currency": f.currency,
                        "electricity_price_per_kwh": float(f.electricity_price_per_kwh)} for f in facilities],
        "lines": [{"id": ln.id, "code": ln.code, "name": ln.name, "description": ln.description} for ln in lines],
        "machines": [{"id": m.id, "code": m.code, "name": m.name, "line_id": m.line_id, "status": m.status} for m in machines],
        "categories": categories,
        "data_range": {"start": lo.isoformat() if lo else None, "end": hi.isoformat() if hi else None},
        "data_sources": {
            "operations": "Synthetic demo data generated with a fixed seed (no physical sensors or live connectivity).",
            "model_training": f"AI4I 2020 Predictive Maintenance Dataset (UCI, CC BY 4.0) — {ai4i_rows:,} rows.",
        },
    }

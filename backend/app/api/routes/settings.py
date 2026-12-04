from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.dependencies import CurrentUser, DbSession, require_roles
from app.core.config import get_settings
from app.models import Facility, User

router = APIRouter(prefix="/settings", tags=["settings"])


class FacilitySettings(BaseModel):
    electricity_price_per_kwh: Decimal = Field(gt=0, le=10, decimal_places=4)
    currency: str = Field(pattern=r"^[A-Z]{3}$")


@router.get("")
def get_app_settings(db: DbSession, user: CurrentUser) -> dict:
    fac = db.execute(select(Facility).where(Facility.organization.has(id=user.organization_id)).order_by(Facility.id)).scalars().first()
    s = get_settings()
    return {
        "facility": {"id": fac.id, "name": fac.name, "electricity_price_per_kwh": float(fac.electricity_price_per_kwh),
                     "currency": fac.currency} if fac else None,
        "assistant": {"ollama_base_url": s.ollama_base_url, "configured_model": s.ollama_model or None},
        "environment": s.environment,
        "can_edit": user.role == "admin",
    }


@router.put("/facility")
def update_facility(body: FacilitySettings, db: DbSession, user: User = Depends(require_roles("admin"))) -> dict:
    fac = db.execute(select(Facility).where(Facility.organization_id == user.organization_id).order_by(Facility.id)).scalars().first()
    if not fac:
        raise HTTPException(status_code=404, detail="Facility not found")
    fac.electricity_price_per_kwh = body.electricity_price_per_kwh
    fac.currency = body.currency
    db.commit()
    return {"electricity_price_per_kwh": float(fac.electricity_price_per_kwh), "currency": fac.currency}


@router.get("/users")
def list_users(db: DbSession, user: User = Depends(require_roles("admin"))) -> dict:
    rows = db.execute(select(User).where(User.organization_id == user.organization_id).order_by(User.id)).scalars()
    return {"rows": [{"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role, "is_active": u.is_active} for u in rows]}

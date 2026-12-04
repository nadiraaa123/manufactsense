from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import select

from app.api.dependencies import CurrentUser, DbSession, require_roles
from app.core.config import get_settings
from app.models import DatasetImport, EnergyRecord, Machine, MachineReading, MaintenanceRecord, Product, ProductionRecord, User
from app.services.data_import.schemas import ENTITIES
from app.services.data_import.service import commit_import, stage_import
from app.services.data_import.validator import FileFormatError, read_table
from app.services.reporting.export import file_response, to_csv_bytes, to_xlsx_bytes

router = APIRouter(prefix="/data", tags=["data management"])
Entity = Literal["production", "energy", "maintenance", "machine_readings"]


@router.get("/entities")
def entities(user: CurrentUser) -> dict:
    return {"rows": [{"key": s.key, "label": s.label, "description": s.description, "unique_key": list(s.unique_key),
                      "columns": [{"name": c.name, "type": c.kind, "required": c.required, "description": c.description,
                                   "choices": list(c.choices), "min": c.min, "max": c.max} for c in s.columns]}
                     for s in ENTITIES.values()]}


@router.get("/templates/{entity}")
def template(entity: Entity, user: CurrentUser, format: Literal["csv", "xlsx"] = "csv"):
    schema = ENTITIES[entity]
    example = [{c.name: c.example for c in schema.columns}]
    if format == "csv":
        return file_response(to_csv_bytes(example, schema.column_names), f"manusense_template_{entity}.csv")
    guide = [{"column": c.name, "type": c.kind, "required": "yes" if c.required else "no", "description": c.description,
              "allowed": ", ".join(c.choices) if c.choices else (f"{c.min:g} – {c.max:g}" if c.min is not None and c.max is not None else "")}
             for c in schema.columns]
    return file_response(to_xlsx_bytes({"data": example, "column guide": guide}), f"manusense_template_{entity}.xlsx")


def _import_dict(imp: DatasetImport, user: User | None = None) -> dict:
    return {"id": imp.id, "entity": imp.entity, "filename": imp.filename, "status": imp.status, "rows_total": imp.rows_total,
            "rows_valid": imp.rows_valid, "rows_invalid": imp.rows_invalid, "rows_duplicate": imp.rows_duplicate,
            "rows_inserted": imp.rows_inserted, "message": imp.message, "created_at": imp.created_at.isoformat() if imp.created_at else None,
            "user": (user or imp.user).full_name if (user or imp.user) else None}


@router.post("/imports/validate", status_code=201)
async def validate_upload(db: DbSession, entity: Entity = Form(...), file: UploadFile = File(...),
                          user: User = Depends(require_roles("admin", "analyst"))) -> dict:
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    content = await file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds the {get_settings().max_upload_mb} MB limit")
    if not content:
        raise HTTPException(status_code=422, detail="The uploaded file is empty")
    try:
        df = read_table(file.filename or "upload", content)
        if df.empty:
            raise FileFormatError("The file has a header but no data rows")
        imp = stage_import(db, user.id, entity, file.filename or "upload", df)
    except FileFormatError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    rep = imp._report
    return {**_import_dict(imp, user), "errors": rep.errors, "duplicates": rep.duplicate_rows[:200],
            "missing_by_column": rep.missing_by_column, "unknown_columns": rep.unknown_columns, "preview": rep.preview,
            "errors_truncated": len(rep.errors) >= 200}


@router.post("/imports/{import_id}/commit")
def commit(import_id: int, db: DbSession, user: User = Depends(require_roles("admin", "analyst"))) -> dict:
    imp = db.get(DatasetImport, import_id)
    if not imp:
        raise HTTPException(status_code=404, detail="Import not found")
    try:
        commit_import(db, imp)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return _import_dict(imp)


@router.post("/imports/{import_id}/discard")
def discard(import_id: int, db: DbSession, user: User = Depends(require_roles("admin", "analyst"))) -> dict:
    imp = db.get(DatasetImport, import_id)
    if not imp:
        raise HTTPException(status_code=404, detail="Import not found")
    if imp.status != "validated":
        raise HTTPException(status_code=409, detail="Only staged imports can be discarded")
    imp.status, imp.staged_payload, imp.message = "discarded", None, "Discarded by user before commit."
    db.commit()
    return _import_dict(imp)


@router.get("/imports")
def history(db: DbSession, user: CurrentUser, page: int = Query(1, ge=1), page_size: int = Query(20, le=100)) -> dict:
    rows = db.execute(select(DatasetImport).order_by(DatasetImport.id.desc()).offset((page - 1) * page_size).limit(page_size)).scalars().all()
    return {"rows": [_import_dict(r) for r in rows]}


@router.get("/export/{entity}")
def export(entity: Entity, db: DbSession, user: CurrentUser, start: date | None = None, end: date | None = None,
           format: Literal["csv", "xlsx"] = "csv"):
    codes = dict(db.execute(select(Machine.id, Machine.code)).all())
    skus = dict(db.execute(select(Product.id, Product.sku)).all())
    if entity == "production":
        stmt = select(ProductionRecord)
        date_col = ProductionRecord.production_date
    elif entity == "energy":
        stmt, date_col = select(EnergyRecord), EnergyRecord.record_date
    elif entity == "maintenance":
        stmt, date_col = select(MaintenanceRecord), MaintenanceRecord.started_at
    else:
        stmt, date_col = select(MachineReading), MachineReading.recorded_at
    if start:
        stmt = stmt.where(date_col >= start)
    if end:
        stmt = stmt.where(date_col <= end) if entity in ("production", "energy") else stmt.where(date_col < date.fromordinal(end.toordinal() + 1))
    rows = []
    for obj in db.execute(stmt.order_by(date_col)).scalars():
        d = {c.name: getattr(obj, c.name) for c in obj.__table__.columns if c.name not in ("id", "created_at", "updated_at")}
        d["machine_code"] = codes.get(d.pop("machine_id"))
        if "product_id" in d:
            d["product_sku"] = skus.get(d.pop("product_id"))
        rows.append({k: (v.isoformat() if hasattr(v, "isoformat") else float(v) if hasattr(v, "as_tuple") else v) for k, v in d.items()})
    if not rows:
        raise HTTPException(status_code=404, detail="No records in the selected range")
    name = f"manusense_{entity}_export"
    if format == "csv":
        return file_response(to_csv_bytes(rows), f"{name}.csv")
    return file_response(to_xlsx_bytes({entity: rows}), f"{name}.xlsx")

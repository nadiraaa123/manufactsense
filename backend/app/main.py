"""ManuSense FastAPI application."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes import (
    anomalies,
    assistant,
    auth,
    dashboard,
    data,
    energy,
    machines,
    maintenance,
    meta,
    notifications,
    production,
    quality,
    reports,
    settings,
)
from app.core.config import get_settings
from app.core.database import engine
from app.core.logging import configure_logging

configure_logging()
log = logging.getLogger("manusense")
cfg = get_settings()

app = FastAPI(
    title="ManuSense API",
    version="1.0.0",
    description="Manufacturing intelligence API: production, OEE, quality, energy, predictive maintenance, anomaly detection "
                "and a data-grounded operations assistant. Operational data in the demo are synthetic.",
    docs_url="/docs", redoc_url="/redoc", openapi_url="/openapi.json",
)
app.add_middleware(CORSMiddleware, allow_origins=cfg.cors_origin_list, allow_credentials=True,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"],
                   expose_headers=["Content-Disposition"])

for r in (auth, meta, dashboard, production, machines, maintenance, anomalies, quality, energy, assistant, data, reports,
          notifications, settings):
    app.include_router(r.router, prefix=cfg.api_v1_prefix)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    errors = [{"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": "Validation failed", "errors": errors})


@app.exception_handler(SQLAlchemyError)
async def db_error_handler(_: Request, exc: SQLAlchemyError):
    log.exception("Database error: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "A database error occurred. Check server logs."})


@app.get("/health", tags=["meta"])
def health() -> dict:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except SQLAlchemyError:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "database": db_ok, "version": app.version}

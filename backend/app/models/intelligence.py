"""ML models, predictions, anomalies, imports and the AI4I source table."""
from datetime import datetime

from sqlalchemy import JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin


class SourceObservation(Base):
    """Rows of the public AI4I 2020 dataset, stored verbatim for transparency and training."""

    __tablename__ = "ai4i_observations"
    udi: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    product_id: Mapped[str] = mapped_column(String(10))
    product_type: Mapped[str] = mapped_column(String(1), index=True)
    air_temperature_k: Mapped[float] = mapped_column(Float)
    process_temperature_k: Mapped[float] = mapped_column(Float)
    rotational_speed_rpm: Mapped[int] = mapped_column(Integer)
    torque_nm: Mapped[float] = mapped_column(Float)
    tool_wear_min: Mapped[int] = mapped_column(Integer)
    machine_failure: Mapped[bool] = mapped_column(Boolean, index=True)
    twf: Mapped[bool] = mapped_column(Boolean)
    hdf: Mapped[bool] = mapped_column(Boolean)
    pwf: Mapped[bool] = mapped_column(Boolean)
    osf: Mapped[bool] = mapped_column(Boolean)
    rnf: Mapped[bool] = mapped_column(Boolean)


class MLModel(TimestampMixin, Base):
    __tablename__ = "ml_models"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    version: Mapped[str] = mapped_column(String(40))
    algorithm: Mapped[str] = mapped_column(String(60))
    task: Mapped[str] = mapped_column(String(40), default="failure_classification")
    artifact_path: Mapped[str] = mapped_column(String(255))
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    decision_threshold: Mapped[float] = mapped_column(Float, default=0.5)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)


RISK_LEVELS = ("low", "medium", "high")


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        CheckConstraint("probability >= 0 AND probability <= 1", name="ck_prediction_prob"),
        CheckConstraint(f"risk_level IN {RISK_LEVELS}", name="ck_prediction_risk"),
        Index("ix_prediction_machine_time", "machine_id", "predicted_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="CASCADE"))
    model_id: Mapped[int] = mapped_column(ForeignKey("ml_models.id", ondelete="CASCADE"), index=True)
    reading_id: Mapped[int | None] = mapped_column(ForeignKey("machine_readings.id", ondelete="SET NULL"))
    predicted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    probability: Mapped[float] = mapped_column(Float)
    risk_level: Mapped[str] = mapped_column(String(10))
    contributing_factors: Mapped[list] = mapped_column(JSON, default=list)
    recommended_action: Mapped[str] = mapped_column(Text)
    machine = relationship("Machine")
    model = relationship("MLModel")


ANOMALY_DOMAINS = ("machine_condition", "production", "downtime", "energy", "quality")


class AnomalyEvent(Base):
    __tablename__ = "anomaly_events"
    __table_args__ = (
        CheckConstraint(f"domain IN {ANOMALY_DOMAINS}", name="ck_anomaly_domain"),
        Index("ix_anomaly_machine_time", "machine_id", "observed_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="CASCADE"))
    domain: Mapped[str] = mapped_column(String(30), index=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    anomaly_score: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(10), index=True)
    features: Mapped[dict] = mapped_column(JSON, default=dict)
    explanation: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    machine = relationship("Machine")


class DatasetImport(TimestampMixin, Base):
    __tablename__ = "dataset_imports"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    entity: Mapped[str] = mapped_column(String(40))
    filename: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), default="validated")  # validated, committed, rejected
    rows_total: Mapped[int] = mapped_column(Integer, default=0)
    rows_valid: Mapped[int] = mapped_column(Integer, default=0)
    rows_invalid: Mapped[int] = mapped_column(Integer, default=0)
    rows_duplicate: Mapped[int] = mapped_column(Integer, default=0)
    rows_inserted: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[list] = mapped_column(JSON, default=list)
    staged_payload: Mapped[list | None] = mapped_column(JSON)
    message: Mapped[str | None] = mapped_column(Text)
    user = relationship("User")

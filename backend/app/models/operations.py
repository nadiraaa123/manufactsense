"""Operational fact tables: production, quality, energy, readings, maintenance, events."""
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin

DATA_SOURCES = ("synthetic", "ai4i", "import")
SHIFTS = (1, 2, 3)


class ProductionRecord(TimestampMixin, Base):
    """One machine, one shift. Planned time, downtime, counts and target."""

    __tablename__ = "production_records"
    __table_args__ = (
        UniqueConstraint("machine_id", "production_date", "shift", name="uq_production_machine_shift"),
        CheckConstraint("shift IN (1, 2, 3)", name="ck_production_shift"),
        CheckConstraint("planned_minutes > 0", name="ck_production_planned"),
        CheckConstraint("downtime_minutes >= 0 AND downtime_minutes <= planned_minutes", name="ck_production_downtime"),
        CheckConstraint("good_units >= 0 AND good_units <= actual_units", name="ck_production_good"),
        CheckConstraint("target_units >= 0 AND actual_units >= 0", name="ck_production_units"),
        Index("ix_production_date_machine", "production_date", "machine_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), index=True)
    production_date: Mapped[date] = mapped_column(Date, index=True)
    shift: Mapped[int] = mapped_column(SmallInteger)
    planned_minutes: Mapped[int] = mapped_column(Integer)
    downtime_minutes: Mapped[int] = mapped_column(Integer, default=0)
    downtime_reason: Mapped[str | None] = mapped_column(String(60))
    target_units: Mapped[int] = mapped_column(Integer)
    actual_units: Mapped[int] = mapped_column(Integer)
    good_units: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(20), default="synthetic")

    machine = relationship("Machine")
    product = relationship("Product")
    inspection: Mapped["QualityInspection | None"] = relationship(back_populates="production_record", uselist=False)


class QualityInspection(TimestampMixin, Base):
    __tablename__ = "quality_inspections"
    __table_args__ = (
        CheckConstraint("defective_units >= 0 AND defective_units <= inspected_units", name="ck_quality_defects"),
        CheckConstraint("reworked_units >= 0 AND reworked_units <= defective_units", name="ck_quality_rework"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    production_record_id: Mapped[int] = mapped_column(
        ForeignKey("production_records.id", ondelete="CASCADE"), unique=True
    )
    inspected_units: Mapped[int] = mapped_column(Integer)
    defective_units: Mapped[int] = mapped_column(Integer)
    # Units that failed first inspection but were successfully reworked (counted good, not first-pass).
    reworked_units: Mapped[int] = mapped_column(Integer, default=0)
    inspector: Mapped[str | None] = mapped_column(String(80))
    source: Mapped[str] = mapped_column(String(20), default="synthetic")
    production_record: Mapped[ProductionRecord] = relationship(back_populates="inspection")
    defects: Mapped[list["QualityDefect"]] = relationship(back_populates="inspection", cascade="all, delete-orphan")


DEFECT_CATEGORIES = ("dimensional", "surface_finish", "burr", "material", "assembly", "other")


class QualityDefect(Base):
    __tablename__ = "quality_defects"
    __table_args__ = (
        UniqueConstraint("inspection_id", "category"),
        CheckConstraint("quantity > 0", name="ck_defect_qty"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    inspection_id: Mapped[int] = mapped_column(ForeignKey("quality_inspections.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(30), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    inspection: Mapped[QualityInspection] = relationship(back_populates="defects")


class EnergyRecord(TimestampMixin, Base):
    __tablename__ = "energy_records"
    __table_args__ = (
        UniqueConstraint("machine_id", "record_date", "shift", name="uq_energy_machine_shift"),
        CheckConstraint("kwh_total >= 0 AND kwh_idle >= 0 AND kwh_idle <= kwh_total", name="ck_energy_kwh"),
        Index("ix_energy_date_machine", "record_date", "machine_id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="CASCADE"), index=True)
    record_date: Mapped[date] = mapped_column(Date, index=True)
    shift: Mapped[int] = mapped_column(SmallInteger)
    kwh_total: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    kwh_idle: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0"))
    peak_kw: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    source: Mapped[str] = mapped_column(String(20), default="synthetic")


class MachineReading(Base):
    """Condition snapshot using the same variables as AI4I 2020 (synthetic for demo machines)."""

    __tablename__ = "machine_readings"
    __table_args__ = (
        UniqueConstraint("machine_id", "recorded_at", name="uq_reading_machine_time"),
        Index("ix_reading_machine_time", "machine_id", "recorded_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="CASCADE"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    air_temperature_k: Mapped[float] = mapped_column(Numeric(6, 2))
    process_temperature_k: Mapped[float] = mapped_column(Numeric(6, 2))
    rotational_speed_rpm: Mapped[int] = mapped_column(Integer)
    torque_nm: Mapped[float] = mapped_column(Numeric(6, 2))
    tool_wear_min: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(20), default="synthetic")


MAINTENANCE_TYPES = ("preventive", "corrective", "tool_change", "inspection")


class MaintenanceRecord(TimestampMixin, Base):
    __tablename__ = "maintenance_records"
    __table_args__ = (
        CheckConstraint(f"maintenance_type IN {MAINTENANCE_TYPES}", name="ck_maintenance_type"),
        CheckConstraint("ended_at IS NULL OR ended_at >= started_at", name="ck_maintenance_time"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="CASCADE"), index=True)
    maintenance_type: Mapped[str] = mapped_column(String(20))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    downtime_minutes: Mapped[int] = mapped_column(Integer, default=0)
    description: Mapped[str] = mapped_column(String(255))
    technician: Mapped[str | None] = mapped_column(String(80))
    cost: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    source: Mapped[str] = mapped_column(String(20), default="synthetic")


class MachineEvent(Base):
    __tablename__ = "machine_events"
    __table_args__ = (Index("ix_event_machine_time", "machine_id", "occurred_at"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="CASCADE"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    event_type: Mapped[str] = mapped_column(String(30))  # status_change, failure, alarm, maintenance
    severity: Mapped[str] = mapped_column(String(20), default="info")
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str | None] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), default="synthetic")
    machine = relationship("Machine")

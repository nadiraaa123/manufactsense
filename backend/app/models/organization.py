"""Organizations, facilities, lines, machines, users and settings."""
from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin


class Organization(TimestampMixin, Base):
    __tablename__ = "organizations"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    facilities: Mapped[list["Facility"]] = relationship(back_populates="organization", cascade="all, delete-orphan")


class Facility(TimestampMixin, Base):
    __tablename__ = "facilities"
    __table_args__ = (UniqueConstraint("organization_id", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(120))
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    # Electricity tariff assumption used for energy cost estimates (configurable in Settings).
    electricity_price_per_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=Decimal("0.1500"))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    organization: Mapped[Organization] = relationship(back_populates="facilities")
    lines: Mapped[list["ProductionLine"]] = relationship(back_populates="facility", cascade="all, delete-orphan")


class ProductionLine(TimestampMixin, Base):
    __tablename__ = "production_lines"
    __table_args__ = (UniqueConstraint("facility_id", "code"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    facility_id: Mapped[int] = mapped_column(ForeignKey("facilities.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(String(255))
    facility: Mapped[Facility] = relationship(back_populates="lines")
    machines: Mapped[list["Machine"]] = relationship(back_populates="line")


MACHINE_STATUSES = ("normal", "warning", "critical", "maintenance")


class Machine(TimestampMixin, Base):
    __tablename__ = "machines"
    __table_args__ = (
        CheckConstraint(f"status IN {MACHINE_STATUSES}", name="ck_machine_status"),
        CheckConstraint("ideal_cycle_time_sec > 0", name="ck_machine_cycle_positive"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    line_id: Mapped[int] = mapped_column(ForeignKey("production_lines.id", ondelete="RESTRICT"), index=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    machine_type: Mapped[str] = mapped_column(String(60))
    # AI4I product quality variant this machine mostly processes (L/M/H). Used as a model feature.
    quality_variant: Mapped[str] = mapped_column(String(1), default="M")
    manufacturer: Mapped[str | None] = mapped_column(String(80))
    commissioned_on: Mapped[date | None] = mapped_column(Date)
    ideal_cycle_time_sec: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    rated_power_kw: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    status: Mapped[str] = mapped_column(String(20), default="normal", index=True)
    operating_hours: Mapped[Decimal] = mapped_column(Numeric(12, 1), default=Decimal("0"))
    line: Mapped[ProductionLine] = relationship(back_populates="machines")


class Product(TimestampMixin, Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60), index=True)
    unit_energy_kwh: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=Decimal("0.5"))


ROLES = ("admin", "analyst", "viewer")


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(f"role IN {ROLES}", name="ck_user_role"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    organization: Mapped[Organization] = relationship()


class Notification(TimestampMixin, Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    severity: Mapped[str] = mapped_column(String(20), default="info")
    title: Mapped[str] = mapped_column(String(160))
    message: Mapped[str] = mapped_column(String(500))
    link: Mapped[str | None] = mapped_column(String(255))
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

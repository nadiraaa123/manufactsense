"""Import schemas: column definitions, validation rules and duplicate keys per entity."""
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Column:
    name: str
    kind: str  # str, int, float, date, datetime, choice
    required: bool = True
    min: float | None = None
    max: float | None = None
    choices: tuple[str, ...] = ()
    description: str = ""
    example: Any = None


@dataclass(frozen=True)
class EntitySchema:
    key: str
    label: str
    description: str
    columns: tuple[Column, ...]
    unique_key: tuple[str, ...]
    row_checks: tuple[str, ...] = field(default_factory=tuple)

    @property
    def column_names(self) -> list[str]:
        return [c.name for c in self.columns]


ENTITIES: dict[str, EntitySchema] = {
    "production": EntitySchema(
        key="production", label="Production records",
        description="One row per machine per shift. Optional inspection columns create a quality inspection.",
        columns=(
            Column("machine_code", "str", description="Existing machine code, e.g. A-01", example="A-01"),
            Column("product_sku", "str", description="Existing product SKU", example="HSG-100"),
            Column("production_date", "date", description="YYYY-MM-DD", example="2026-12-01"),
            Column("shift", "int", min=1, max=3, description="1, 2 or 3", example=1),
            Column("planned_minutes", "int", min=1, max=1440, example=450),
            Column("downtime_minutes", "int", min=0, max=1440, example=35),
            Column("downtime_reason", "str", required=False, example="minor_stops"),
            Column("target_units", "int", min=0, example=250),
            Column("actual_units", "int", min=0, example=241),
            Column("good_units", "int", min=0, example=238),
            Column("reworked_units", "int", required=False, min=0, example=1),
        ),
        unique_key=("machine_code", "production_date", "shift"),
        row_checks=("downtime_le_planned", "good_le_actual", "rework_le_defects"),
    ),
    "energy": EntitySchema(
        key="energy", label="Energy records", description="Energy consumption per machine per shift.",
        columns=(
            Column("machine_code", "str", example="A-01"),
            Column("record_date", "date", example="2026-12-01"),
            Column("shift", "int", min=1, max=3, example=1),
            Column("kwh_total", "float", min=0, max=100000, example=104.2),
            Column("kwh_idle", "float", min=0, max=100000, required=False, example=6.1),
            Column("peak_kw", "float", min=0, max=10000, example=14.8),
        ),
        unique_key=("machine_code", "record_date", "shift"),
        row_checks=("idle_le_total",),
    ),
    "maintenance": EntitySchema(
        key="maintenance", label="Maintenance records", description="Maintenance jobs (preventive, corrective, tool change, inspection).",
        columns=(
            Column("machine_code", "str", example="B-03"),
            Column("maintenance_type", "choice", choices=("preventive", "corrective", "tool_change", "inspection"), example="preventive"),
            Column("started_at", "datetime", description="ISO 8601, e.g. 2026-12-01T08:30:00Z", example="2026-12-01T08:30:00Z"),
            Column("ended_at", "datetime", required=False, example="2026-12-01T10:00:00Z"),
            Column("downtime_minutes", "int", min=0, max=100000, example=90),
            Column("description", "str", example="Scheduled lubrication and calibration"),
            Column("technician", "str", required=False, example="R. Okafor"),
            Column("cost", "float", required=False, min=0, example=320.0),
        ),
        unique_key=("machine_code", "started_at", "maintenance_type"),
        row_checks=("end_after_start",),
    ),
    "machine_readings": EntitySchema(
        key="machine_readings", label="Machine condition readings",
        description="Condition snapshots with the AI4I 2020 variables. Imported rows are scored by the next re-score run.",
        columns=(
            Column("machine_code", "str", example="C-02"),
            Column("recorded_at", "datetime", example="2026-12-01T10:00:00Z"),
            Column("air_temperature_k", "float", min=250, max=350, example=298.4),
            Column("process_temperature_k", "float", min=250, max=360, example=308.9),
            Column("rotational_speed_rpm", "int", min=500, max=4000, example=1540),
            Column("torque_nm", "float", min=0, max=150, example=41.3),
            Column("tool_wear_min", "int", min=0, max=400, example=120),
        ),
        unique_key=("machine_code", "recorded_at"),
    ),
}

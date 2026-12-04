"""Static description of the fictitious demo plant used for synthetic data.

Everything here is invented for demonstration. "Meridian Components" is not a real company.
"""
from dataclasses import dataclass, field
from datetime import date

ORG_NAME = "Meridian Components (Demo)"
FACILITY = {"code": "PLT-01", "name": "Plant 01 — Demo Facility", "timezone": "UTC"}

PERIOD_START = date(2026, 6, 1)
PERIOD_END = date(2026, 11, 30)  # inclusive
SHIFT_START_HOURS = {1: 6, 2: 14, 3: 22}
SHIFT_MINUTES = 480
PLANNED_BREAK_MINUTES = 30  # excluded from planned production time
PLANNED_MINUTES = SHIFT_MINUTES - PLANNED_BREAK_MINUTES  # 450
TARGET_EFFICIENCY = 0.88  # shift target assumes 88% of ideal-rate output over planned time

LINES = [
    {"code": "LA", "name": "Line A — Precision Machining", "description": "Tight-tolerance housings and shafts (H/M variants)."},
    {"code": "LB", "name": "Line B — General Machining", "description": "Mixed-volume brackets and flanges (M/L variants)."},
    {"code": "LC", "name": "Line C — High-Volume Machining", "description": "High-volume, lower-tolerance parts (L variant)."},
]

PRODUCTS = [
    {"sku": "HSG-100", "name": "Gearbox Housing 100", "category": "Housings", "unit_energy_kwh": 0.42},
    {"sku": "HSG-220", "name": "Pump Housing 220", "category": "Housings", "unit_energy_kwh": 0.55},
    {"sku": "SHF-030", "name": "Drive Shaft 30mm", "category": "Shafts", "unit_energy_kwh": 0.30},
    {"sku": "SHF-045", "name": "Drive Shaft 45mm", "category": "Shafts", "unit_energy_kwh": 0.38},
    {"sku": "BRK-010", "name": "Mounting Bracket 10", "category": "Brackets", "unit_energy_kwh": 0.18},
    {"sku": "BRK-025", "name": "Support Bracket 25", "category": "Brackets", "unit_energy_kwh": 0.22},
    {"sku": "FLG-080", "name": "Flange 80", "category": "Flanges", "unit_energy_kwh": 0.27},
    {"sku": "FLG-120", "name": "Flange 120", "category": "Flanges", "unit_energy_kwh": 0.33},
]


@dataclass(frozen=True)
class MachineSpec:
    code: str
    name: str
    line: str
    machine_type: str
    variant: str  # AI4I quality variant L/M/H
    cycle_sec: float
    rated_kw: float
    nominal_rpm: float
    products: tuple[str, ...]
    base_defect_rate: float
    manufacturer: str = "Generic CNC"
    commissioned: date = date(2019, 3, 1)
    # Scripted degradation episodes: (start, end, kind)
    episodes: tuple[tuple[date, date, str], ...] = field(default_factory=tuple)


MACHINES: list[MachineSpec] = [
    MachineSpec("A-01", "CNC Mill A1", "LA", "CNC Milling Center", "H", 95, 22, 1500, ("HSG-100", "HSG-220"), 0.010, "Generic CNC", date(2018, 5, 1)),
    MachineSpec("A-02", "CNC Mill A2", "LA", "CNC Milling Center", "H", 98, 22, 1480, ("HSG-100", "HSG-220"), 0.011, "Generic CNC", date(2019, 2, 1)),
    MachineSpec("A-03", "CNC Lathe A3", "LA", "CNC Lathe", "M", 62, 15, 1650, ("SHF-030", "SHF-045"), 0.012, "Generic Turning", date(2020, 7, 1)),
    MachineSpec("A-04", "CNC Lathe A4", "LA", "CNC Lathe", "M", 60, 15, 1660, ("SHF-030", "SHF-045"), 0.012, "Generic Turning", date(2017, 9, 1),
                episodes=((date(2026, 11, 22), date(2026, 11, 30), "spindle_vibration"),)),
    MachineSpec("B-01", "CNC Mill B1", "LB", "CNC Milling Center", "M", 55, 18, 1540, ("BRK-010", "BRK-025", "FLG-080"), 0.018, "Generic CNC", date(2019, 11, 1)),
    MachineSpec("B-02", "CNC Mill B2", "LB", "CNC Milling Center", "M", 56, 18, 1530, ("BRK-025", "FLG-080", "FLG-120"), 0.019, "Generic CNC", date(2020, 1, 1)),
    MachineSpec("B-03", "CNC Mill B3", "LB", "CNC Milling Center", "M", 57, 18, 1520, ("FLG-080", "FLG-120"), 0.020, "Generic CNC", date(2016, 4, 1),
                episodes=((date(2026, 10, 28), date(2026, 11, 30), "cooling_degradation"),)),
    MachineSpec("B-04", "Drill Station B4", "LB", "CNC Drilling Station", "L", 40, 11, 1600, ("BRK-010", "BRK-025"), 0.017, "Generic Drilling", date(2021, 6, 1)),
    MachineSpec("C-01", "CNC Mill C1", "LC", "CNC Milling Center", "L", 38, 18, 1560, ("BRK-010", "FLG-080"), 0.026, "Generic CNC", date(2021, 3, 1)),
    MachineSpec("C-02", "CNC Mill C2", "LC", "CNC Milling Center", "L", 37, 18, 1550, ("BRK-010", "FLG-080", "FLG-120"), 0.027, "Generic CNC", date(2018, 8, 1),
                episodes=((date(2026, 11, 8), date(2026, 11, 30), "overload"),)),
    MachineSpec("C-03", "CNC Lathe C3", "LC", "CNC Lathe", "L", 34, 15, 1700, ("SHF-030",), 0.025, "Generic Turning", date(2022, 1, 1)),
    MachineSpec("C-04", "Drill Station C4", "LC", "CNC Drilling Station", "L", 30, 11, 1620, ("BRK-010", "BRK-025"), 0.024, "Generic Drilling", date(2021, 9, 1),
                episodes=((date(2026, 9, 9), date(2026, 9, 21), "air_leak"),)),
]

# Plant-wide disruptions (line code, start, end, reason, extra downtime minutes per shift)
DISRUPTIONS = [
    ("LB", date(2026, 11, 12), date(2026, 11, 13), "material_shortage", 210),
    ("LA", date(2026, 8, 4), date(2026, 8, 4), "changeover", 120),
    ("LC", date(2026, 7, 15), date(2026, 7, 16), "material_shortage", 150),
]

TECHNICIANS = ["R. Okafor", "L. Fischer", "S. Tanaka", "M. Alvarez", "J. Novak"]
INSPECTORS = ["QC Team 1", "QC Team 2", "QC Team 3"]

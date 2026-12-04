"""Reproducible synthetic manufacturing operations generator.

Produces shift-level production, quality, energy, condition readings, maintenance and events for the
fictitious demo plant in ``plant_config``. Condition readings use the same five process variables as the
public AI4I 2020 dataset, and failures are triggered with the failure rules documented for AI4I 2020
(Matzka, 2020): tool wear failure (TWF), heat dissipation failure (HDF), power failure (PWF),
overstrain failure (OSF) and random failure (RNF). This keeps the synthetic machines consistent with the
data the failure-risk model is trained on — but it also means demo predictions are illustrative, not
evidence of real-world accuracy. Model evaluation is done only on held-out AI4I rows.

Every record produced here is labelled ``source="synthetic"``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

import numpy as np

from app.data_generation import plant_config as cfg

OSF_LIMITS = {"L": 11000, "M": 12000, "H": 13000}
WEAR_PER_SHIFT = {"H": 30.0, "M": 26.0, "L": 22.0}
DEFECT_CATEGORIES = ["dimensional", "surface_finish", "burr", "material", "assembly", "other"]
BASE_DEFECT_WEIGHTS = np.array([0.30, 0.25, 0.20, 0.10, 0.05, 0.10])


@dataclass
class GeneratedData:
    production: list[dict] = field(default_factory=list)
    inspections: list[dict] = field(default_factory=list)  # aligned 1:1 with production (same index)
    energy: list[dict] = field(default_factory=list)
    readings: list[dict] = field(default_factory=list)
    maintenance: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    operating_hours: dict[str, float] = field(default_factory=dict)


def ai4i_failure_modes(air_k: float, proc_k: float, rpm: float, torque: float, wear: float,
                       variant: str, tool_life: float, rng: np.random.Generator) -> list[str]:
    """Apply the AI4I 2020 failure rules to a single observation."""
    modes = []
    if wear >= tool_life:
        modes.append("TWF")
    if (proc_k - air_k) < 8.6 and rpm < 1380:
        modes.append("HDF")
    power_w = torque * rpm * 2 * math.pi / 60
    if power_w < 3500 or power_w > 9000:
        modes.append("PWF")
    if wear * torque > OSF_LIMITS[variant]:
        modes.append("OSF")
    if rng.random() < 0.0005:
        modes.append("RNF")
    return modes


def _episode_intensity(spec: cfg.MachineSpec, day: date, kind: str) -> float:
    """0..1 ramp within an active episode of the given kind, else 0."""
    for start, end, k in spec.episodes:
        if k == kind and start <= day <= end:
            span = max((end - start).days, 1)
            return min(1.0, 0.25 + 0.75 * (day - start).days / span)
    return 0.0


def _disruption(line: str, day: date) -> tuple[str, int] | None:
    for code, start, end, reason, minutes in cfg.DISRUPTIONS:
        if code == line and start <= day <= end:
            return reason, minutes
    return None


def _ts(day: date, shift: int, hour_offset: float = 0.0) -> datetime:
    base = datetime(day.year, day.month, day.day, tzinfo=UTC) + timedelta(hours=cfg.SHIFT_START_HOURS[shift])
    return base + timedelta(hours=hour_offset)


FAILURE_TEXT = {
    "TWF": "Tool wear failure — cutting tool exceeded its usable life",
    "HDF": "Heat dissipation failure — low air/process temperature difference at low spindle speed",
    "PWF": "Power failure — mechanical power outside the operating window",
    "OSF": "Overstrain failure — tool wear × torque exceeded the strain limit",
    "RNF": "Random failure — no identifiable process cause",
}


def generate(seed: int = 42, start: date = cfg.PERIOD_START, end: date = cfg.PERIOD_END) -> GeneratedData:
    rng = np.random.default_rng(seed)
    out = GeneratedData()
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    products = {p["sku"]: p for p in cfg.PRODUCTS}

    for m_index, spec in enumerate(cfg.MACHINES):
        wear = float(rng.uniform(0, 120))
        tool_life = float(rng.uniform(200, 240))
        change_at = float(rng.normal(185, 10))
        cooldown = 0  # shifts after a repair during which rule-based failures are suppressed
        status = "normal"
        pm_offset = int(rng.integers(0, 21))
        run_minutes_total = 0.0
        open_maintenance_started: datetime | None = None
        warned_episodes: set[str] = set()

        def add_event(ts: datetime, etype: str, severity: str, message: str, frm=None, to=None):
            out.events.append({"machine": spec.code, "occurred_at": ts, "event_type": etype, "severity": severity,
                               "from_status": frm, "to_status": to, "message": message, "source": "synthetic"})

        for d_index, day in enumerate(days):
            season = 2.5 * math.sin(2 * math.pi * (day.timetuple().tm_yday - 120) / 365)
            day_air = 297.6 + season + rng.normal(0, 0.5)
            heat = _episode_intensity(spec, day, "heat_dissipation") or _episode_intensity(spec, day, "cooling_degradation")
            overload = _episode_intensity(spec, day, "overload")
            vibration = _episode_intensity(spec, day, "spindle_vibration")
            leak = _episode_intensity(spec, day, "air_leak") > 0

            for kind, intensity in (("cooling_degradation", heat), ("overload", overload), ("spindle_vibration", vibration)):
                if intensity > 0 and kind not in warned_episodes:
                    warned_episodes.add(kind)
                    msg = {
                        "cooling_degradation": "Operator note: process temperature running close to ambient; coolant flow check requested.",
                        "overload": "Operator note: spindle load higher than usual on current job mix.",
                        "spindle_vibration": "Operator note: audible spindle vibration and chatter marks on parts.",
                    }[kind]
                    add_event(_ts(day, 1, 1), "alarm", "warning", msg, status, "warning")
                    status = "warning"
            if leak and "air_leak" not in warned_episodes:
                warned_episodes.add("air_leak")

            for shift in (1, 2, 3):
                if open_maintenance_started is not None:
                    # Machine is down for an open (unfinished) maintenance job.
                    out.production.append(_production_row(spec, day, shift, products, rng, cfg.PLANNED_MINUTES, "breakdown", 0, 0))
                    out.inspections.append({"inspected_units": 0, "defective_units": 0, "reworked_units": 0,
                                            "inspector": None, "defects": {}})
                    out.energy.append(_energy_row(spec, day, shift, 0, 0, maintenance_minutes=cfg.PLANNED_MINUTES,
                                                  cutting_kw=0, leak=leak, rng=rng))
                    continue

                # ---------- condition reading (mid-shift snapshot) ----------
                shift_temp = {1: 0.4, 2: 0.9, 3: -0.9}[shift]
                air = day_air + shift_temp + rng.normal(0, 0.4)
                diff = 10.0 + rng.normal(0, 0.45) - heat * 1.9
                proc = air + diff
                rpm = spec.nominal_rpm + rng.normal(0, 55) - heat * 160 + vibration * rng.normal(0, 60)
                variant_torque = {"H": 2.0, "M": 0.0, "L": -1.0}[spec.variant]
                torque = 40 + (spec.nominal_rpm - rpm) * 0.05 + variant_torque + rng.normal(0, 4.0) + overload * 15
                torque = float(np.clip(torque, 4, 80))
                rpm = int(round(np.clip(rpm, 1150, 2900)))
                reading_ts = _ts(day, shift, 4)
                out.readings.append({"machine": spec.code, "recorded_at": reading_ts, "air_temperature_k": round(air, 1),
                                     "process_temperature_k": round(proc, 1), "rotational_speed_rpm": rpm,
                                     "torque_nm": round(torque, 1), "tool_wear_min": int(round(wear)), "source": "synthetic"})

                modes = ai4i_failure_modes(air, proc, rpm, torque, wear, spec.variant, tool_life, rng)
                if cooldown > 0:
                    modes = [m for m in modes if m == "TWF"]
                    cooldown -= 1

                downtime = 0
                parts: dict[str, int] = {}
                minor = int(rng.poisson(7) * rng.uniform(1, 2.6))
                parts["minor_stops"] = minor
                maintenance_minutes = 0

                # Preventive maintenance every 21 days on shift 1.
                if shift == 1 and (d_index + pm_offset) % 21 == 0:
                    pm = int(rng.integers(75, 120))
                    parts["planned_maintenance"] = pm
                    maintenance_minutes += pm
                    t0 = _ts(day, 1, 0.5)
                    out.maintenance.append({"machine": spec.code, "maintenance_type": "preventive", "started_at": t0,
                                            "ended_at": t0 + timedelta(minutes=pm), "downtime_minutes": pm,
                                            "description": "Scheduled preventive maintenance: lubrication, axis calibration, coolant check",
                                            "technician": cfg.TECHNICIANS[int(rng.integers(len(cfg.TECHNICIANS)))],
                                            "cost": round(float(rng.uniform(250, 450)), 2), "source": "synthetic"})

                if modes:
                    breakdown = int(rng.integers(90, 300))
                    parts["breakdown"] = breakdown
                    maintenance_minutes += breakdown
                    fail_ts = reading_ts + timedelta(minutes=int(rng.integers(5, 60)))
                    text = "; ".join(FAILURE_TEXT[m] for m in modes)
                    add_event(fail_ts, "failure", "critical", f"Machine failure recorded ({', '.join(modes)}): {text}.", status, "critical")
                    add_event(fail_ts + timedelta(minutes=15), "status_change", "info", "Corrective maintenance started.", "critical", "maintenance")
                    add_event(fail_ts + timedelta(minutes=breakdown), "status_change", "info", "Machine returned to service after repair.", "maintenance", "normal")
                    out.maintenance.append({"machine": spec.code, "maintenance_type": "corrective", "started_at": fail_ts + timedelta(minutes=15),
                                            "ended_at": fail_ts + timedelta(minutes=breakdown), "downtime_minutes": breakdown,
                                            "description": f"Corrective repair after {', '.join(modes)}",
                                            "technician": cfg.TECHNICIANS[int(rng.integers(len(cfg.TECHNICIANS)))],
                                            "cost": round(float(rng.uniform(800, 3800)), 2), "source": "synthetic"})
                    status = "normal" if not (heat or overload or vibration) else "warning"
                    cooldown = 6
                    if any(m in modes for m in ("TWF", "OSF")):
                        wear, tool_life, change_at = 0.0, float(rng.uniform(200, 240)), float(rng.normal(185, 10))

                if wear + WEAR_PER_SHIFT[spec.variant] * (1 + overload * 0.4) >= change_at:
                    parts["tool_change"] = int(rng.integers(15, 26))
                    t0 = _ts(day, shift, 2)
                    out.maintenance.append({"machine": spec.code, "maintenance_type": "tool_change", "started_at": t0,
                                            "ended_at": t0 + timedelta(minutes=parts["tool_change"]),
                                            "downtime_minutes": parts["tool_change"],
                                            "description": f"Planned tool change at {int(wear)} min tool wear",
                                            "technician": cfg.TECHNICIANS[int(rng.integers(len(cfg.TECHNICIANS)))],
                                            "cost": round(float(rng.uniform(60, 140)), 2), "source": "synthetic"})
                    wear, tool_life = 0.0, float(rng.uniform(200, 240))
                    # Occasionally the planned change point drifts late, which is what creates TWF/OSF risk.
                    change_at = float(rng.normal(185, 10)) + (30 if rng.random() < 0.06 else 0)

                disruption = _disruption(spec.line, day)
                if disruption:
                    parts[disruption[0]] = disruption[1] + int(rng.integers(-20, 20))

                downtime = min(sum(parts.values()), cfg.PLANNED_MINUTES)
                major = {k: v for k, v in parts.items() if k != "minor_stops"}
                reason = max(major, key=major.get) if major and max(major.values()) >= 15 else ("minor_stops" if minor else None)
                run = cfg.PLANNED_MINUTES - downtime

                perf = float(np.clip(rng.normal(0.905, 0.025) - (0.015 if shift == 3 else 0) - heat * 0.08 - overload * 0.04
                                     - vibration * 0.10, 0.5, 0.99))
                actual = int(run * 60 / spec.cycle_sec * perf)
                trend = 0.006 if (spec.line == "LC" and day >= date(2026, 11, 1)) else 0.0
                rate = (spec.base_defect_rate + max(0.0, wear - 150) / 100 * 0.012 + (0.003 if shift == 3 else 0)
                        + heat * 0.012 + overload * 0.015 + vibration * 0.035 + trend)
                rate = float(max(0.0, rate + rng.normal(0, spec.base_defect_rate * 0.15)))
                defective = int(rng.binomial(actual, min(rate, 0.5))) if actual else 0
                reworked = int(rng.binomial(defective, 0.45)) if defective else 0
                weights = BASE_DEFECT_WEIGHTS.copy()
                weights[0] += 0.15 * overload + 0.1 * vibration + (0.08 if wear > 150 else 0)
                weights[1] += 0.2 * vibration + (0.06 if wear > 150 else 0)
                weights /= weights.sum()
                counts = rng.multinomial(defective, weights) if defective else np.zeros(6, dtype=int)
                out.production.append(_production_row(spec, day, shift, products, rng, downtime, reason, actual, actual - defective))
                out.inspections.append({"inspected_units": actual, "defective_units": defective, "reworked_units": reworked,
                                        "inspector": cfg.INSPECTORS[shift - 1],
                                        "defects": {c: int(n) for c, n in zip(DEFECT_CATEGORIES, counts) if n > 0}})

                power_kw = torque * rpm * 2 * math.pi / 60 / 1000
                cutting_kw = power_kw * 1.35 + spec.rated_kw * 0.25
                out.energy.append(_energy_row(spec, day, shift, run, downtime - maintenance_minutes, maintenance_minutes,
                                              cutting_kw * (1 + heat * 0.08), leak, rng))

                run_minutes_total += run
                wear += WEAR_PER_SHIFT[spec.variant] * (run / cfg.PLANNED_MINUTES) * (1 + overload * 0.4) * rng.uniform(0.85, 1.15)

            # Scripted open maintenance job: A-04 spindle repair stays open at the end of the period.
            if vibration > 0 and day == date(2026, 11, 29) and open_maintenance_started is None:
                t0 = _ts(day, 3, 0.5)
                open_maintenance_started = t0
                out.maintenance.append({"machine": spec.code, "maintenance_type": "corrective", "started_at": t0, "ended_at": None,
                                        "downtime_minutes": 0, "description": "Spindle bearing replacement (in progress, awaiting parts)",
                                        "technician": cfg.TECHNICIANS[0], "cost": None, "source": "synthetic"})
                add_event(t0, "status_change", "warning", "Machine taken out of service for spindle bearing replacement.", status, "maintenance")
                status = "maintenance"

        years = (cfg.PERIOD_START - spec.commissioned).days / 365.25
        out.operating_hours[spec.code] = round(years * 5600 + run_minutes_total / 60, 1)
    return out


def _production_row(spec, day, shift, products, rng, downtime, reason, actual, good) -> dict:
    sku = spec.products[int(rng.integers(len(spec.products)))]
    target = int(cfg.PLANNED_MINUTES * 60 / spec.cycle_sec * cfg.TARGET_EFFICIENCY)
    return {"machine": spec.code, "product": sku, "production_date": day, "shift": shift,
            "planned_minutes": cfg.PLANNED_MINUTES, "downtime_minutes": int(downtime), "downtime_reason": reason,
            "target_units": target, "actual_units": int(actual), "good_units": int(good), "source": "synthetic"}


def _energy_row(spec, day, shift, run_minutes, idle_minutes, maintenance_minutes, cutting_kw, leak, rng) -> dict:
    idle_kw = spec.rated_kw * 0.18
    idle_hours = (max(idle_minutes, 0) + cfg.PLANNED_BREAK_MINUTES) / 60
    off_hours = maintenance_minutes / 60
    leak_kwh = 3.5 * 8 if leak else 0.0
    kwh_idle = idle_kw * idle_hours + spec.rated_kw * 0.04 * off_hours + leak_kwh
    kwh_run = cutting_kw * run_minutes / 60
    noise = float(rng.normal(1, 0.02))
    total = (kwh_run + kwh_idle) * noise
    return {"machine": spec.code, "record_date": day, "shift": shift, "kwh_total": round(total, 2),
            "kwh_idle": round(min(kwh_idle * noise, total), 2),
            "peak_kw": round(max(cutting_kw, idle_kw) * float(rng.uniform(1.2, 1.4)), 2), "source": "synthetic"}

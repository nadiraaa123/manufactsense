"""Controlled analytical functions the assistant may call. No free-form SQL is ever generated.

Each function returns structured, verified facts plus a deterministic answer used when no LLM is available.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AnomalyEvent, Machine, MaintenanceRecord, Prediction, ProductionLine
from app.services.analytics import energy, quality
from app.services.analytics import production as prod
from app.services.analytics.filters import AnalyticsFilter, data_range
from app.services.scoring_service import CURRENT_WINDOW, active_model, current_predictions


@dataclass
class Context:
    intent: str
    title: str
    period: dict
    facts: list[dict] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    answer: str = ""
    links: list[dict] = field(default_factory=list)

    def fact(self, label: str, value: str, source: str) -> None:
        self.facts.append({"label": label, "value": value, "source": source})


def _pct(x: float | None, digits: int = 1) -> str:
    return "n/a" if x is None else f"{x * 100:.{digits}f}%"


def resolve_period(db: Session, question: str) -> tuple[AnalyticsFilter, str]:
    lo, hi = data_range(db)
    hi = hi or date.today()
    q = question.lower()
    # "Today" is the last day with data: the demo dataset ends before the real calendar date.
    if re.search(r"\b(today|yesterday|last (day|shift))\b", q):
        return AnalyticsFilter(hi, hi), f"{hi:%b %d, %Y} (latest day of data)"
    if re.search(r"\b(this|last|past|previous) week\b|\b(last|past) 7 days\b|\bweekly\b", q):
        return AnalyticsFilter(hi - timedelta(days=6), hi), "the last 7 days of data"
    if re.search(r"\b(last|previous) month\b", q):
        end = hi.replace(day=1) - timedelta(days=1)
        return AnalyticsFilter(end.replace(day=1), end), f"{end:%B %Y}"
    if re.search(r"\b(this month|month to date|mtd|monthly)\b|\bmonth\b", q):
        start = hi.replace(day=1)
        return AnalyticsFilter(start, hi), f"{start:%B %Y} (month to date)"
    if re.search(r"\bquarter\b|\b90 days\b|\b3 months\b", q):
        return AnalyticsFilter(hi - timedelta(days=89), hi), "the last 90 days of data"
    return AnalyticsFilter(hi - timedelta(days=29), hi), "the last 30 days of data"


def _period(f: AnalyticsFilter, label: str) -> dict:
    return {"start": f.start.isoformat(), "end": f.end.isoformat(), "label": label}


def find_lines(db: Session, question: str) -> list[ProductionLine]:
    lines = db.execute(select(ProductionLine).order_by(ProductionLine.code)).scalars().all()
    q = question.lower()
    found = []
    for line in lines:
        letter = line.code[-1].lower()
        if re.search(rf"\bline\s*{letter}\b", q) or line.code.lower() in q.split():
            found.append(line)
    return found


def find_machine(db: Session, question: str) -> Machine | None:
    m = re.search(r"\b([abc])[-\s]?0?(\d)\b", question, re.IGNORECASE)
    if not m:
        return None
    code = f"{m.group(1).upper()}-0{m.group(2)}"
    return db.execute(select(Machine).where(Machine.code == code)).scalars().first()


def _latest_risks(db: Session) -> list[tuple[Prediction, Machine]]:
    model = active_model(db)
    if not model:
        return []
    current = current_predictions(db, model)
    machines = {m.id: m for m in db.execute(select(Machine)).scalars()}
    pairs = [(p, machines[mid]) for mid, p in current.items() if mid in machines]
    return sorted(pairs, key=lambda pm: pm[0].probability, reverse=True)


def failure_risk(db: Session, question: str) -> Context:
    rows = _latest_risks(db)
    ctx = Context("failure_risk", "Machine failure risk", {"label": f"highest score in each machine's last {CURRENT_WINDOW} condition snapshots"})
    if not rows:
        ctx.answer = "No failure-risk predictions are available. Train the model and run scoring first."
        return ctx
    top_p, top_m = rows[0]
    for p, m in rows[:5]:
        ctx.fact(f"{m.code} {m.name}", f"{p.risk_level} risk, score {p.probability:.0%} (status: {m.status})", "predictions")
    factors = ", ".join(f"{f['label']} {f['value']}{(' ' + f['unit']) if f['unit'] else ''}" for f in top_p.contributing_factors[:2])
    ctx.fact(f"Top drivers for {top_m.code}", factors or "n/a", "model explanation (occlusion)")
    ctx.recommendations = [p.recommended_action for p, _ in rows[:3] if p.risk_level != "low"] or ["No machine is above the low-risk band; continue routine maintenance."]
    ctx.answer = (f"{top_m.code} ({top_m.name}) has the highest model risk score at {top_p.probability:.0%} ({top_p.risk_level} risk), "
                  f"mainly driven by {factors}. This is a model estimate from recent synthetic condition snapshots, not a confirmed failure.")
    ctx.links = [{"label": f"Open {top_m.code}", "href": f"/machines/{top_m.id}"}, {"label": "Predictive maintenance", "href": "/maintenance"}]
    return ctx


def production_change(db: Session, question: str) -> Context:
    f, label = resolve_period(db, question)
    prev = f.previous()
    cur_k, prev_k = prod.kpis(db, f), prod.kpis(db, prev)
    ctx = Context("production_change", "Production output change", _period(f, label))
    change = prod.pct_change(cur_k["actual_units"], prev_k["actual_units"])
    ctx.fact("Output (current)", f"{cur_k['actual_units']:,} units", "production_records")
    ctx.fact(f"Output (previous {f.days} days)", f"{prev_k['actual_units']:,} units", "production_records")
    ctx.fact("Change", _pct(change), "calculated")
    for comp in ("availability", "performance", "quality", "oee"):
        ctx.fact(comp.upper() if comp == "oee" else comp.title(), f"{_pct(cur_k[comp])} vs {_pct(prev_k[comp])}", "calculated")
    ctx.fact("Downtime", f"{int(cur_k['downtime_minutes']):,} min vs {int(prev_k['downtime_minutes']):,} min", "production_records")
    cur_losses = {x["reason"]: x["minutes"] for x in prod.downtime_losses(db, f)}
    prev_losses = {x["reason"]: x["minutes"] for x in prod.downtime_losses(db, prev)}
    deltas = sorted(((r, cur_losses.get(r, 0) - prev_losses.get(r, 0)) for r in set(cur_losses) | set(prev_losses)), key=lambda x: x[1], reverse=True)
    for r, d in deltas[:2]:
        if d > 0:
            ctx.fact(f"Downtime increase: {r.replace('_', ' ')}", f"+{d:,} min", "production_records")
    cur_m = {r["code"]: r for r in prod.breakdown(db, f, "machine")}
    prev_m = {r["code"]: r for r in prod.breakdown(db, prev, "machine")}
    drops = sorted(((c, cur_m[c]["actual_units"] - prev_m[c]["actual_units"]) for c in cur_m if c in prev_m), key=lambda x: x[1])
    for c, d in drops[:2]:
        if d < 0:
            ctx.fact(f"Largest machine decline: {c}", f"{d:,} units", "production_records")
    direction = "decreased" if (change or 0) < 0 else "increased"
    drivers = [f"{r.replace('_', ' ')} (+{d:,} min)" for r, d in deltas[:2] if d > 0]
    ctx.answer = (f"Output {direction} {_pct(abs(change or 0))} to {cur_k['actual_units']:,} units over {label} compared with the previous {f.days} days. "
                  + (f"The biggest downtime increases were {', '.join(drivers)}. " if drivers else "")
                  + (f"Machines with the largest declines: {', '.join(f'{c} ({d:,})' for c, d in drops[:2] if d < 0)}." if drops and drops[0][1] < 0 else ""))
    ctx.recommendations = ["Review the downtime reason codes for the machines with the largest declines.",
                           "Confirm whether material or maintenance events explain the change before adjusting targets."]
    ctx.links = [{"label": "Production analytics", "href": "/production"}]
    return ctx


def defect_by_line(db: Session, question: str) -> Context:
    f, label = resolve_period(db, question)
    rows = sorted(quality.by_dimension(db, f, "line"), key=lambda r: r["defect_rate"] or 0, reverse=True)
    prev = {r["key"]: r for r in quality.by_dimension(db, f.previous(), "line")}
    ctx = Context("defect_by_line", "Defect rate by production line", _period(f, label))
    for r in rows:
        p = prev.get(r["key"])
        ctx.fact(r["label"], f"{_pct(r['defect_rate'], 2)} defect rate ({r['defective_units']:,} of {r['inspected_units']:,})"
                 + (f"; previous period {_pct(p['defect_rate'], 2)}" if p else ""), "quality_inspections")
    cats = quality.defect_categories(db, f)
    if cats:
        ctx.fact("Most common defect category", f"{cats[0]['category'].replace('_', ' ')} ({cats[0]['share']:.0%})", "quality_defects")
    if rows:
        top = rows[0]
        ctx.answer = f"{top['label']} has the highest defect rate over {label} at {_pct(top['defect_rate'], 2)}."
        ctx.recommendations = [f"Review tool-change discipline and fixture setup on {top['label'].split(' — ')[0]}.",
                               "Compare defect categories by machine to isolate the main contributor."]
    ctx.links = [{"label": "Quality analytics", "href": "/quality"}]
    return ctx


def period_summary(db: Session, question: str) -> Context:
    f, label = resolve_period(db, question)
    cur, prev = prod.kpis(db, f), prod.kpis(db, f.previous())
    q = quality.summary(db, f)
    e = energy.summary(db, f)
    ctx = Context("period_summary", "Operational summary", _period(f, label))
    ctx.fact("Output", f"{cur['actual_units']:,} units ({_pct(cur['target_achievement'])} of target)", "production_records")
    ctx.fact("OEE", f"{_pct(cur['oee'])} (previous period {_pct(prev['oee'])})", "calculated")
    ctx.fact("Availability / Performance / Quality", f"{_pct(cur['availability'])} / {_pct(cur['performance'])} / {_pct(cur['quality'])}", "calculated")
    ctx.fact("Downtime", f"{int(cur['downtime_minutes']):,} min", "production_records")
    ctx.fact("First-pass yield", _pct(q["first_pass_yield"], 2), "quality_inspections")
    ctx.fact("Energy", f"{e['kwh_total']:,.0f} kWh ({e['kwh_per_unit'] or 0:.3f} kWh/unit, est. {e['currency']} {e['estimated_cost']:,.0f})", "energy_records (synthetic)")
    lo, hi = f.start, f.end
    n_fail = db.execute(select(func.count()).select_from(MaintenanceRecord).where(
        MaintenanceRecord.maintenance_type == "corrective", func.date(MaintenanceRecord.started_at).between(lo, hi))).scalar()
    ctx.fact("Corrective maintenance jobs", str(n_fail), "maintenance_records")
    n_anom = db.execute(select(func.count()).select_from(AnomalyEvent).where(func.date(AnomalyEvent.observed_at).between(lo, hi),
                                                                               AnomalyEvent.severity == "high")).scalar()
    ctx.fact("High-severity anomalies", str(n_anom), "anomaly_events")
    risks = [f"{m.code} ({p.risk_level})" for p, m in _latest_risks(db) if p.risk_level != "low"]
    ctx.fact("Machines above low risk", ", ".join(risks) or "none", "predictions")
    notes = prod.interpret(cur, prev, f)
    ctx.answer = f"Over {label}: " + " ".join(notes)
    ctx.recommendations = ["Prioritise inspections for machines above the low-risk band."] if risks else []
    ctx.recommendations.append("Review the downtime Pareto on the Production page for the largest loss.")
    ctx.links = [{"label": "Dashboard", "href": "/dashboard"}, {"label": "Reports", "href": "/reports"}]
    return ctx


def maintenance_priorities(db: Session, question: str) -> Context:
    ctx = Context("maintenance_priorities", "Maintenance priorities", {"label": "current state"})
    risks = _latest_risks(db)
    rank = 1
    for p, m in risks:
        if p.risk_level == "low" and m.status not in ("maintenance", "warning", "critical"):
            continue
        ctx.fact(f"#{rank} {m.code} {m.name}", f"status {m.status}, {p.risk_level} risk ({p.probability:.0%})", "machines / predictions")
        ctx.recommendations.append(f"{m.code}: {p.recommended_action}")
        rank += 1
    open_jobs = db.execute(select(MaintenanceRecord, Machine).join(Machine).where(MaintenanceRecord.ended_at.is_(None))).all()
    for job, m in open_jobs:
        ctx.fact(f"Open job on {m.code}", job.description, "maintenance_records")
    latest = db.execute(select(func.max(AnomalyEvent.observed_at))).scalar()
    if latest:
        recent = db.execute(select(AnomalyEvent, Machine).join(Machine).where(AnomalyEvent.severity == "high",
                            AnomalyEvent.observed_at >= latest - timedelta(days=7)).order_by(AnomalyEvent.observed_at.desc()).limit(3)).all()
        for a, m in recent:
            ctx.fact(f"Recent anomaly on {m.code}", f"{a.domain.replace('_', ' ')} on {a.observed_at:%Y-%m-%d}", "anomaly_events")
    ctx.answer = ("Prioritise machines in this order: " + ", ".join(f["label"].split(" ", 1)[1].split(" ")[0] for f in ctx.facts if f["label"].startswith("#"))
                  + "." if ctx.facts else "No machine currently needs priority attention.")
    if not ctx.recommendations:
        ctx.recommendations = ["Continue the preventive maintenance schedule."]
    ctx.links = [{"label": "Predictive maintenance", "href": "/maintenance"}]
    return ctx


def energy_comparison(db: Session, question: str) -> Context:
    f, label = resolve_period(db, question)
    lines = find_lines(db, question)
    rows = energy.by_dimension(db, f, "line")
    if lines:
        codes = {ln.code for ln in lines}
        rows = [r for r in rows if r["key"] in codes] or rows
    ctx = Context("energy_comparison", "Energy comparison", _period(f, label))
    for r in rows:
        ctx.fact(r["label"], f"{r['kwh_total']:,.0f} kWh, {r['kwh_per_unit'] or 0:.3f} kWh/unit, idle share {_pct(r['idle_share'])}",
                 "energy_records (synthetic)")
    if len(rows) >= 2:
        a, b = sorted(rows, key=lambda r: r["kwh_per_unit"] or 0, reverse=True)[:2]
        ctx.answer = (f"Over {label}, {a['label']} uses {a['kwh_per_unit']:.3f} kWh per unit versus {b['kwh_per_unit']:.3f} for {b['label']} "
                      f"({prod.pct_change(a['kwh_per_unit'], b['kwh_per_unit']):+.0%}). Totals: {a['kwh_total']:,.0f} vs {b['kwh_total']:,.0f} kWh. "
                      "Energy figures are synthetic estimates.")
    elif rows:
        ctx.answer = f"{rows[0]['label']} used {rows[0]['kwh_total']:,.0f} kWh over {label}."
    ctx.recommendations = ["Investigate lines or machines with a rising idle-energy share (equipment left running, air leaks)."]
    ctx.links = [{"label": "Energy analytics", "href": "/energy"}]
    return ctx


def downtime_causes(db: Session, question: str) -> Context:
    f, label = resolve_period(db, question)
    losses = prod.downtime_losses(db, f)
    ctx = Context("downtime_causes", "Downtime causes", _period(f, label))
    for loss in losses[:5]:
        ctx.fact(loss["reason"].replace("_", " ").title(), f"{loss['minutes']:,} min ({loss['share']:.0%}, {loss['shifts']} shifts)", "production_records")
    if losses:
        ctx.answer = f"The largest downtime cause over {label} was {losses[0]['reason'].replace('_', ' ')} at {losses[0]['minutes']:,} minutes ({losses[0]['share']:.0%})."
    ctx.recommendations = ["Target the top downtime reason first; minor stops usually respond to standard work and quick changeover practices."]
    ctx.links = [{"label": "Production analytics", "href": "/production"}]
    return ctx


def machine_status(db: Session, question: str, machine: Machine) -> Context:
    f, label = resolve_period(db, question)
    k = prod.kpis(db, AnalyticsFilter(f.start, f.end, machine_id=machine.id))
    ctx = Context("machine_status", f"{machine.code} overview", _period(f, label))
    ctx.fact("Status", machine.status, "machines")
    ctx.fact("OEE", _pct(k["oee"]), "calculated")
    ctx.fact("Output", f"{k['actual_units']:,} units", "production_records")
    ctx.fact("Downtime", f"{int(k['downtime_minutes']):,} min", "production_records")
    risk = next(((p, m) for p, m in _latest_risks(db) if m.id == machine.id), None)
    if risk:
        ctx.fact("Failure risk", f"{risk[0].risk_level} ({risk[0].probability:.0%})", "predictions")
        ctx.recommendations.append(risk[0].recommended_action)
    ctx.answer = (f"{machine.code} ({machine.name}) is currently '{machine.status}', with OEE of {_pct(k['oee'])} over {label}"
                  + (f" and a {risk[0].risk_level} model risk score ({risk[0].probability:.0%})." if risk else "."))
    ctx.links = [{"label": f"Open {machine.code}", "href": f"/machines/{machine.id}"}]
    return ctx


INTENT_KEYWORDS = [
    ("maintenance_priorities", ("prioriti", "maintenance team", "what should", "priority", "actions")),
    ("failure_risk", ("failure risk", "risk", "likely to fail", "fail")),
    ("energy_comparison", ("energy", "kwh", "electric", "power consumption")),
    ("defect_by_line", ("defect", "quality", "scrap", "yield")),
    ("downtime_causes", ("downtime", "stoppage", "why did machines stop")),
    ("production_change", ("output", "production", "decrease", "drop", "decline", "increase")),
    ("period_summary", ("summary", "summarize", "summarise", "overview", "performance", "how did", "how are")),
]


def classify(question: str) -> str:
    q = question.lower()
    for intent, keywords in INTENT_KEYWORDS:
        if any(k in q for k in keywords):
            return intent
    return "period_summary"


def build_context(db: Session, question: str) -> Context:
    machine = find_machine(db, question)
    intent = classify(question)
    if machine and intent in ("period_summary", "failure_risk"):
        return machine_status(db, question, machine)
    return {
        "failure_risk": failure_risk, "production_change": production_change, "defect_by_line": defect_by_line,
        "period_summary": period_summary, "maintenance_priorities": maintenance_priorities,
        "energy_comparison": energy_comparison, "downtime_causes": downtime_causes,
    }[intent](db, question)


SUGGESTED_QUESTIONS = [
    "Which machine has the highest failure risk?",
    "Why did production output decrease this month?",
    "Which production line has the highest defect rate?",
    "Summarize the operational performance this week.",
    "What actions should the maintenance team prioritize?",
    "Compare energy consumption between Line A and Line B.",
    "What were the main downtime causes in the last 30 days?",
]

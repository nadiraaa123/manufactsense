"""Operational report assembly (shared by JSON, Excel, CSV and PDF outputs)."""
from __future__ import annotations

import io
from datetime import UTC, datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AnomalyEvent, Machine, MaintenanceRecord, Organization
from app.services.ai_assistant.context import _latest_risks
from app.services.analytics import energy, quality
from app.services.analytics import production as prod
from app.services.analytics.filters import AnalyticsFilter


def build_report(db: Session, f: AnalyticsFilter) -> dict:
    cur, prev = prod.kpis(db, f), prod.kpis(db, f.previous())
    q = quality.summary(db, f)
    e = energy.summary(db, f)
    def scoped(stmt, machine_col):
        if f.machine_id:
            stmt = stmt.where(machine_col == f.machine_id)
        if f.line_id:
            stmt = stmt.where(machine_col.in_(select(Machine.id).where(Machine.line_id == f.line_id)))
        return stmt

    maint = db.execute(scoped(select(MaintenanceRecord.maintenance_type, func.count(), func.coalesce(func.sum(MaintenanceRecord.downtime_minutes), 0),
                                     func.coalesce(func.sum(MaintenanceRecord.cost), 0))
                              .where(func.date(MaintenanceRecord.started_at).between(f.start, f.end)), MaintenanceRecord.machine_id)
                       .group_by(MaintenanceRecord.maintenance_type)).all()
    anomalies = db.execute(scoped(select(AnomalyEvent.domain, func.count()).where(func.date(AnomalyEvent.observed_at).between(f.start, f.end)),
                                  AnomalyEvent.machine_id).group_by(AnomalyEvent.domain)).all()
    org = db.execute(select(Organization).order_by(Organization.id)).scalars().first()
    kpi_rows = [
        ("Units produced", cur["actual_units"], prev["actual_units"], "int"),
        ("Target achievement", cur["target_achievement"], prev["target_achievement"], "pct"),
        ("OEE", cur["oee"], prev["oee"], "pct"),
        ("Availability", cur["availability"], prev["availability"], "pct"),
        ("Performance", cur["performance"], prev["performance"], "pct"),
        ("Quality (first pass)", cur["quality"], prev["quality"], "pct"),
        ("Downtime (min)", cur["downtime_minutes"], prev["downtime_minutes"], "int"),
        ("Defect rate", cur["defect_rate"], prev["defect_rate"], "pct2"),
        ("Energy (kWh, synthetic)", cur["energy_kwh"], prev["energy_kwh"], "int"),
        ("Energy per unit (kWh)", cur["energy_per_unit_kwh"], prev["energy_per_unit_kwh"], "f3"),
    ]
    return {
        "organization": org.name if org else "",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "period": {"start": f.start.isoformat(), "end": f.end.isoformat(), "days": f.days,
                   "previous_start": f.previous().start.isoformat(), "previous_end": f.previous().end.isoformat()},
        "kpis": [{"metric": m, "current": c, "previous": p, "change": prod.pct_change(c, p), "format": fmt} for m, c, p, fmt in kpi_rows],
        "by_line": prod.breakdown(db, f, "line"),
        "by_machine": prod.breakdown(db, f, "machine"),
        "downtime": prod.downtime_losses(db, f),
        "quality": q, "defect_categories": quality.defect_categories(db, f), "quality_insights": quality.insights(db, f),
        "energy": e,
        "maintenance": [{"type": t, "jobs": int(n), "downtime_minutes": int(d), "cost": float(c)} for t, n, d, c in maint],
        "anomalies": [{"domain": d, "count": int(n)} for d, n in anomalies],
        "risks": [{"machine": m.code, "name": m.name, "status": m.status, "risk_level": p.risk_level, "probability": p.probability,
                   "recommended_action": p.recommended_action} for p, m in _latest_risks(db)
                  if (p.risk_level != "low" or m.status != "normal")
                  and (not f.line_id or m.line_id == f.line_id) and (not f.machine_id or m.id == f.machine_id)],
        "insights": prod.interpret(cur, prev, f),
        "data_note": "Operational data are synthetic demo records generated with a fixed seed. Failure-risk scores come from a model "
                     "trained on the public AI4I 2020 dataset and are estimates, not confirmed failures.",
    }


def fmt(v, kind: str) -> str:
    if v is None:
        return "—"
    return {"int": f"{v:,.0f}", "pct": f"{v:.1%}", "pct2": f"{v:.2%}", "f3": f"{v:.3f}"}.get(kind, str(v))


def change_label(k: dict) -> str:
    """Rates change in percentage points; counts and totals change in relative %."""
    if k["current"] is None or k["previous"] is None:
        return "—"
    if k["format"].startswith("pct"):
        return f"{(k['current'] - k['previous']) * 100:+.1f} pts"
    return f"{k['change']:+.1%}" if k["change"] is not None else "—"


def report_sheets(r: dict) -> dict[str, list[dict]]:
    return {
        "KPIs": [{"metric": k["metric"], "current": k["current"], "previous": k["previous"],
                  "change": change_label(k)} for k in r["kpis"]],
        "By line": [{k: row[k] for k in ("label", "actual_units", "target_units", "target_achievement", "oee", "availability",
                                          "performance", "quality", "downtime_minutes")} for row in r["by_line"]],
        "By machine": [{k: row[k] for k in ("label", "actual_units", "target_units", "oee", "availability", "performance",
                                             "quality", "downtime_minutes")} for row in r["by_machine"]],
        "Downtime": r["downtime"],
        "Defects": r["defect_categories"],
        "Maintenance": r["maintenance"],
        "Failure risk": r["risks"],
    }


def render_pdf(r: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title="ManuSense Operational Report")
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=16, textColor=navy, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=11.5, textColor=navy, spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9, leading=12, textColor=colors.HexColor("#334155"))
    small = ParagraphStyle("small", parent=body, fontSize=7.5, textColor=colors.HexColor("#64748B"))

    def table(data, widths):
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")), ("TEXTCOLOR", (0, 0), (-1, 0), navy),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor("#CBD5E1")),
            ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        return t

    p = r["period"]
    story = [Paragraph("ManuSense — Operational Performance Report", h1),
             Paragraph(f"{r['organization']} · {p['start']} to {p['end']} ({p['days']} days) · compared with {p['previous_start']} to {p['previous_end']}", body),
             Paragraph(f"Generated {r['generated_at']}", small), Spacer(1, 6)]
    story.append(Paragraph("Key indicators", h2))
    rows = [["Metric", "Current", "Previous", "Change"]]
    for k in r["kpis"]:
        rows.append([k["metric"], fmt(k["current"], k["format"]), fmt(k["previous"], k["format"]), change_label(k)])
    story.append(table(rows, [70 * mm, 35 * mm, 35 * mm, 30 * mm]))
    if r["insights"]:
        story.append(Paragraph("Summary", h2))
        for s in r["insights"]:
            story.append(Paragraph("• " + s, body))
    story.append(Paragraph("Performance by production line", h2))
    rows = [["Line", "Units", "Target", "OEE", "Avail.", "Perf.", "Quality"]]
    for ln in r["by_line"]:
        rows.append([ln["label"], fmt(ln["actual_units"], "int"), fmt(ln["target_units"], "int"), fmt(ln["oee"], "pct"),
                     fmt(ln["availability"], "pct"), fmt(ln["performance"], "pct"), fmt(ln["quality"], "pct")])
    story.append(table(rows, [58 * mm, 22 * mm, 22 * mm, 17 * mm, 17 * mm, 17 * mm, 17 * mm]))
    story.append(Paragraph("Downtime by reason", h2))
    rows = [["Reason", "Minutes", "Share", "Shifts affected"]] + [[d["reason"].replace("_", " ").title(), fmt(d["minutes"], "int"),
                                                                   fmt(d["share"], "pct"), str(d["shifts"])] for d in r["downtime"]]
    story.append(table(rows, [70 * mm, 35 * mm, 30 * mm, 35 * mm]))
    story.append(Paragraph("Quality", h2))
    q = r["quality"]
    story.append(Paragraph(f"Inspected {fmt(q['inspected_units'], 'int')} units; defect rate {fmt(q['defect_rate'], 'pct2')}; "
                           f"first-pass yield {fmt(q['first_pass_yield'], 'pct2')}; reworked {fmt(q['reworked_units'], 'int')}; "
                           f"scrapped {fmt(q['scrapped_units'], 'int')}.", body))
    for i in r["quality_insights"][:4]:
        story.append(Paragraph("• " + i["text"], body))
    e = r["energy"]
    story.append(Paragraph("Energy (synthetic estimates)", h2))
    story.append(Paragraph(f"{fmt(e['kwh_total'], 'int')} kWh total, {fmt(e['kwh_per_unit'], 'f3')} kWh per unit, idle share "
                           f"{fmt(e['idle_share'], 'pct')}. Estimated cost {e['currency']} {e['estimated_cost']:,.0f} at "
                           f"{e['price_per_kwh']:.4f} {e['currency']}/kWh (configurable assumption).", body))
    story.append(Paragraph("Machine failure risk (model estimates)", h2))
    rows = [["Machine", "Status", "Risk", "Score", "Recommended action"]]
    for k in r["risks"]:
        rows.append([k["machine"], k["status"], k["risk_level"], fmt(k["probability"], "pct"), Paragraph(k["recommended_action"], small)])
    story.append(table(rows, [18 * mm, 24 * mm, 16 * mm, 16 * mm, 96 * mm]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(r["data_note"], small))
    doc.build(story)
    return buf.getvalue()



"""API integration tests against the seeded PostgreSQL test database."""
import io

from openpyxl import load_workbook
from sqlalchemy import text

API = "/api/v1"


def test_health(client):
    assert client.get("/health").json()["database"] is True


def test_login_failure_and_protected_routes(client):
    assert client.post(f"{API}/auth/login", json={"email": "admin@manusense.demo", "password": "nope"}).status_code == 401
    assert client.get(f"{API}/dashboard/summary").status_code == 401
    assert client.get(f"{API}/dashboard/summary", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_me(client, analyst_headers):
    r = client.get(f"{API}/auth/me", headers=analyst_headers)
    assert r.status_code == 200 and r.json()["role"] == "analyst"


def test_register_creates_viewer_and_rejects_duplicates(client):
    body = {"email": "new.user@example.com", "full_name": "New User", "password": "abc12345"}
    r = client.post(f"{API}/auth/register", json=body)
    assert r.status_code == 201 and r.json()["user"]["role"] == "viewer"
    assert client.post(f"{API}/auth/register", json=body).status_code == 409
    assert client.post(f"{API}/auth/register", json={**body, "email": "x@example.com", "password": "short"}).status_code == 422


def test_dashboard_kpis_match_direct_sql(client, admin_headers, db):
    r = client.get(f"{API}/dashboard/summary", params={"start": "2026-11-03", "end": "2026-11-30"}, headers=admin_headers)
    assert r.status_code == 200
    k = r.json()["kpis"]
    row = db.execute(text("""
        SELECT SUM(actual_units) a, SUM(target_units) tgt, SUM(good_units) g, SUM(planned_minutes) p, SUM(downtime_minutes) d,
               SUM(actual_units * m.ideal_cycle_time_sec / 60.0) ideal
        FROM production_records pr JOIN machines m ON m.id = pr.machine_id
        WHERE production_date BETWEEN '2026-11-03' AND '2026-11-30'""")).one()
    availability = (row.p - row.d) / row.p
    performance = float(row.ideal) / (row.p - row.d)
    quality = row.g / row.a
    assert k["actual_units"]["current"] == row.a
    assert abs(k["target_achievement"]["current"] - row.a / row.tgt) < 1e-9
    assert abs(k["oee"]["current"] - availability * performance * quality) < 1e-6
    energy = db.execute(text("SELECT SUM(kwh_total) FROM energy_records WHERE record_date BETWEEN '2026-11-03' AND '2026-11-30'")).scalar()
    assert abs(k["energy_kwh"]["current"] - float(energy)) < 0.01


def test_filters_narrow_results(client, admin_headers, seeded_db):
    params = {"start": "2026-11-03", "end": "2026-11-30"}
    total = client.get(f"{API}/production/summary", params=params, headers=admin_headers).json()["kpis"]["actual_units"]["current"]
    line_id = seeded_db["lines"]["LA"]
    line = client.get(f"{API}/production/summary", params={**params, "line_id": line_id}, headers=admin_headers).json()
    shift = client.get(f"{API}/production/summary", params={**params, "shift": 3}, headers=admin_headers).json()
    assert 0 < line["kpis"]["actual_units"]["current"] < total
    assert 0 < shift["kpis"]["actual_units"]["current"] < total
    rows = client.get(f"{API}/production/breakdown", params={**params, "by": "line"}, headers=admin_headers).json()["rows"]
    assert sum(r["actual_units"] for r in rows) == total
    assert client.get(f"{API}/production/breakdown", params={"by": "bogus"}, headers=admin_headers).status_code == 422


def test_production_export_csv_and_xlsx(client, admin_headers):
    r = client.get(f"{API}/production/export", params={"format": "csv", "start": "2026-11-29", "end": "2026-11-30"}, headers=admin_headers)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert lines[0].startswith("date,shift,line,machine") and len(lines) == 1 + 12 * 2 * 3
    r = client.get(f"{API}/production/export", params={"format": "xlsx"}, headers=admin_headers)
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Summary by line", "Shift records"]


def test_machines_and_detail(client, admin_headers, seeded_db):
    rows = client.get(f"{API}/machines", headers=admin_headers).json()["rows"]
    assert len(rows) == 12
    assert {r["status"] for r in rows} <= {"normal", "warning", "critical", "maintenance"}
    a04 = next(r for r in rows if r["code"] == "A-04")
    assert a04["status"] == "maintenance"  # open maintenance job at period end
    mid = seeded_db["machines"]["C-02"]
    d = client.get(f"{API}/machines/{mid}", headers=admin_headers).json()
    assert d["machine"]["code"] == "C-02" and d["prediction"]["risk_level"] in {"low", "medium", "high"}
    readings = client.get(f"{API}/machines/{mid}/readings", headers=admin_headers).json()
    assert readings["rows"] and "No live sensor" in readings["note"]
    assert client.get(f"{API}/machines/99999", headers=admin_headers).status_code == 404


def test_predictions_and_model_report(client, admin_headers):
    p = client.get(f"{API}/maintenance/predictions", headers=admin_headers).json()
    assert len(p["rows"]) == 12
    probs = [r["probability"] for r in p["rows"]]
    assert probs == sorted(probs, reverse=True)
    assert "not a confirmed failure" in p["disclaimer"]
    m = client.get(f"{API}/maintenance/model", headers=admin_headers).json()
    assert m["report"]["excluded_columns"] and m["comparison"] and m["report"]["caveats"]


def test_manual_prediction_validation(client, viewer_headers):
    body = {"product_type": "L", "air_temperature_k": 300, "process_temperature_k": 310, "rotational_speed_rpm": 1500,
            "torque_nm": 60, "tool_wear_min": 215}
    r = client.post(f"{API}/maintenance/predict", json=body, headers=viewer_headers)
    assert r.status_code == 200 and 0 <= r.json()["probability"] <= 1
    assert client.post(f"{API}/maintenance/predict", json={**body, "torque_nm": -5}, headers=viewer_headers).status_code == 422


def test_role_based_access(client, viewer_headers, analyst_headers):
    assert client.post(f"{API}/maintenance/rescore", headers=viewer_headers).status_code == 403
    assert client.post(f"{API}/maintenance/rescore", headers=analyst_headers).status_code == 403
    files = {"file": ("x.csv", b"a,b\n1,2\n", "text/csv")}
    assert client.post(f"{API}/data/imports/validate", data={"entity": "energy"}, files=files, headers=viewer_headers).status_code == 403
    assert client.put(f"{API}/settings/facility", json={"electricity_price_per_kwh": 0.2, "currency": "EUR"}, headers=analyst_headers).status_code == 403


def test_anomalies_quality_energy(client, admin_headers):
    a = client.get(f"{API}/anomalies", headers=admin_headers).json()
    assert a["method"]["limitations"] and isinstance(a["rows"], list)
    q = client.get(f"{API}/quality/summary", headers=admin_headers).json()
    fpy = q["kpis"]["first_pass_yield"]["current"]
    assert 0.9 < fpy < 1
    assert abs(sum(c["share"] for c in q["categories"]) - 1) < 1e-9
    e = client.get(f"{API}/energy/summary", headers=admin_headers).json()
    assert e["assumptions"] and e["kpis"]["kwh_total"]["current"] > 0


def test_energy_cost_follows_tariff_setting(client, admin_headers):
    before = client.get(f"{API}/energy/summary", headers=admin_headers).json()["kpis"]
    assert client.put(f"{API}/settings/facility", json={"electricity_price_per_kwh": 0.30, "currency": "EUR"}, headers=admin_headers).status_code == 200
    after = client.get(f"{API}/energy/summary", headers=admin_headers).json()
    assert after["tariff"] == {"price_per_kwh": 0.3, "currency": "EUR"}
    assert abs(after["kpis"]["estimated_cost"]["current"] - before["kwh_total"]["current"] * 0.30) < 0.01
    client.put(f"{API}/settings/facility", json={"electricity_price_per_kwh": 0.15, "currency": "USD"}, headers=admin_headers)


def test_import_validate_commit_flow(client, analyst_headers, db):
    csv = ("machine_code,record_date,shift,kwh_total,kwh_idle,peak_kw\n"
           "A-01,2026-12-01,1,100.5,5.2,15.1\n"
           "A-01,2026-12-01,1,100.5,5.2,15.1\n"   # duplicate in file
           "A-01,2026-11-30,1,99,4,15\n"           # exists in DB
           "A-02,2026-12-01,1,10,20,15\n"          # idle > total
           "A-03,2026-12-01,2,90,4,14\n")
    r = client.post(f"{API}/data/imports/validate", data={"entity": "energy"},
                    files={"file": ("energy.csv", csv.encode(), "text/csv")}, headers=analyst_headers)
    assert r.status_code == 201, r.text
    body = r.json()
    assert (body["rows_total"], body["rows_valid"], body["rows_invalid"], body["rows_duplicate"]) == (5, 2, 1, 2)
    assert body["status"] == "validated" and len(body["preview"]) == 2
    c = client.post(f"{API}/data/imports/{body['id']}/commit", headers=analyst_headers)
    assert c.status_code == 200 and c.json()["rows_inserted"] == 2
    assert db.execute(text("SELECT COUNT(*) FROM energy_records WHERE source='import'")).scalar() == 2
    assert client.post(f"{API}/data/imports/{body['id']}/commit", headers=analyst_headers).status_code == 409
    hist = client.get(f"{API}/data/imports", headers=analyst_headers).json()["rows"]
    assert hist[0]["status"] == "committed"


def test_import_rejects_bad_files(client, analyst_headers):
    r = client.post(f"{API}/data/imports/validate", data={"entity": "energy"},
                    files={"file": ("x.csv", b"foo,bar\n1,2\n", "text/csv")}, headers=analyst_headers)
    assert r.status_code == 422 and "Missing required columns" in r.json()["detail"]
    r = client.post(f"{API}/data/imports/validate", data={"entity": "energy"},
                    files={"file": ("x.txt", b"hello", "text/plain")}, headers=analyst_headers)
    assert r.status_code == 422


def test_templates_and_export(client, viewer_headers):
    r = client.get(f"{API}/data/templates/production", headers=viewer_headers)
    assert r.status_code == 200 and r.text.startswith("machine_code,product_sku")
    r = client.get(f"{API}/data/templates/maintenance", params={"format": "xlsx"}, headers=viewer_headers)
    assert load_workbook(io.BytesIO(r.content)).sheetnames == ["data", "column guide"]
    r = client.get(f"{API}/data/export/maintenance", headers=viewer_headers)
    assert r.status_code == 200 and "machine_code" in r.text.splitlines()[0]


def test_reports_all_formats(client, admin_headers):
    s = client.get(f"{API}/reports/summary", headers=admin_headers).json()
    assert s["kpis"][0]["metric"] == "Units produced" and s["data_note"]
    pdf = client.get(f"{API}/reports/export", params={"format": "pdf"}, headers=admin_headers)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    xlsx = client.get(f"{API}/reports/export", params={"format": "xlsx"}, headers=admin_headers)
    assert "KPIs" in load_workbook(io.BytesIO(xlsx.content)).sheetnames


def test_assistant_endpoint_fallback(client, viewer_headers):
    st = client.get(f"{API}/assistant/status", headers=viewer_headers).json()
    assert st["available"] is False and st["mode"] == "rule_based" and st["suggestions"]
    r = client.post(f"{API}/assistant/ask", json={"question": "Which machine has the highest failure risk?"}, headers=viewer_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["intent"] == "failure_risk" and body["mode"] == "rule_based" and body["facts"]
    assert client.post(f"{API}/assistant/ask", json={"question": "x"}, headers=viewer_headers).status_code == 422


def test_notifications(client, admin_headers):
    n = client.get(f"{API}/notifications", headers=admin_headers).json()
    if n["rows"]:
        nid = n["rows"][0]["id"]
        assert client.post(f"{API}/notifications/{nid}/read", headers=admin_headers).json()["is_read"] is True
    assert client.post(f"{API}/notifications/read-all", headers=admin_headers).status_code == 200
    assert client.get(f"{API}/notifications", headers=admin_headers).json()["unread"] == 0


def test_status_agrees_with_displayed_risk(client, admin_headers):
    """The risk shown next to a machine must be the one that drove its status (no 'Critical' beside 'Low risk')."""
    rows = client.get("/api/v1/machines", headers=admin_headers).json()["rows"]
    for r in rows:
        if r["status"] == "critical":
            assert r["risk"]["risk_level"] == "high", r["code"]
        if r["status"] == "normal" and r["risk"]:
            assert r["risk"]["risk_level"] == "low", r["code"]
    preds = {p["machine_id"]: p for p in client.get("/api/v1/maintenance/predictions", headers=admin_headers).json()["rows"]}
    for r in rows:
        if r["risk"]:
            assert preds[r["id"]]["probability"] == r["risk"]["probability"]


def test_anomaly_counts_follow_line_filter(client, admin_headers):
    all_ = client.get("/api/v1/anomalies", headers=admin_headers, params={"page_size": 200}).json()
    line_id = client.get("/api/v1/meta/context", headers=admin_headers).json()["lines"][0]["id"]
    one = client.get("/api/v1/anomalies", headers=admin_headers, params={"line_id": line_id, "page_size": 200}).json()
    assert sum(c["count"] for c in one["counts"]) == one["total"]
    assert sum(c["count"] for c in all_["counts"]) == all_["total"]
    assert one["total"] <= all_["total"]

# API documentation

The base URL is `http://localhost:8000/api/v1`. While the backend is running, interactive docs are available at `/docs` (Swagger UI) and `/redoc`, and the machine-readable schema at `/openapi.json`. That schema is the source of truth. This page explains the conventions and the endpoints that need context.

All examples below were captured from the local demo server. Tokens are truncated.

## Authentication

JSON Web Tokens (HS256, signed with `JWT_SECRET_KEY`), sent as `Authorization: Bearer <token>`. Tokens last `ACCESS_TOKEN_EXPIRE_MINUTES` (default 480). There is no refresh token: when a token expires the client gets `401` and the frontend sends the user back to `/login`.

```http
POST /api/v1/auth/login
Content-Type: application/json

{"email": "analyst@manusense.demo", "password": "…"}
```

```json
{"access_token": "eyJhbGciOiJI…", "token_type": "bearer", "expires_in": 28800,
 "user": {"id": 2, "email": "analyst@manusense.demo", "full_name": "Jordan Analyst",
          "role": "analyst", "organization_id": 1}}
```

| Endpoint | Purpose |
|---|---|
| `POST /auth/login` | Log in with a JSON body (used by the frontend) |
| `POST /auth/token` | OAuth2 password form, so that Swagger UI's **Authorize** button works |
| `POST /auth/register` | Creates a **viewer** account. Returns `403` when `ALLOW_REGISTRATION=false` and `409` for a duplicate email |
| `GET /auth/me` | The current user |

### Roles

Every endpoint needs a valid token except `/auth/login`, `/auth/token`, `/auth/register` and `/health`. Writes are restricted:

| Action | viewer | analyst | admin |
|---|:-:|:-:|:-:|
| Read all analytics, export CSV/XLSX/PDF, ask the assistant | ✓ | ✓ | ✓ |
| Triage anomalies (`PATCH /anomalies/{id}`) | – | ✓ | ✓ |
| Validate, commit or discard imports | – | ✓ | ✓ |
| Re-run scoring (`POST /maintenance/rescore`) | – | – | ✓ |
| Change tariff and facility settings, list users | – | – | ✓ |

A forbidden action returns `403 {"detail": "Insufficient permissions for this action"}`. Roles are checked on the server. The frontend's disabled buttons are a convenience only.

## Common filter parameters

Analytics endpoints accept the same `Filter` query parameters:

| Param | Type | Default | Notes |
|---|---|---|---|
| `start` | date `YYYY-MM-DD` | 30 days before `end` | inclusive |
| `end` | date | latest date that has data | inclusive |
| `line_id` | int | – | |
| `machine_id` | int | – | |
| `shift` | int 1–3 | – | |
| `category` | string ≤ 60 | – | product category |

Responses echo the resolved filter in a `filter` object, so the client always knows which period was actually used. For KPI endpoints, the comparison period is the window of the same length immediately before `start`.

Paginated lists take `page` (≥ 1) and `page_size` (maximum per endpoint: 500 for production records, 200 for anomalies, 100 for import history). They return `{items, total, page, page_size}`.

## Errors

| Status | Body | When |
|---|---|---|
| 401 | `{"detail": "Not authenticated"}` / `"Incorrect email or password"` | missing, invalid or expired token |
| 403 | `{"detail": "Insufficient permissions for this action"}` | role check failed |
| 404 | `{"detail": "…not found"}` | unknown id |
| 409 | `{"detail": "…"}` | duplicate registration; committing or discarding an import that is no longer staged |
| 413 | `{"detail": "File exceeds the 10 MB limit"}` | upload too large |
| 422 | `{"detail": "Validation failed", "errors": [{"field": "query.shift", "message": "Input should be less than or equal to 3"}]}` | request validation |
| 500 | `{"detail": "A database error occurred. Check server logs."}` | SQLAlchemy errors. Details are logged, never returned to the client |

## Endpoints

### Context and dashboard

| Method | Path | Description |
|---|---|---|
| GET | `/meta/context` | Organisation, facilities, lines, machines, products and the date range that has data. Used to populate filters |
| GET | `/dashboard/summary` | KPIs with previous-period values, plus daily trend, by-line comparison, machine status counts, quality trend, recent events and rule-based insights |

Each KPI in `dashboard/summary` has the shape `{current, previous, change}`, where `change` is relative (`(current − previous) / previous`):

```json
"oee": {"current": 0.8039, "previous": 0.8488, "change": -0.0529},
"downtime_minutes": {"current": 11894.0, "previous": 6152.0, "change": 0.9334}
```

The UI shows rate KPIs (OEE, availability, defect rate…) as a change in **percentage points** and quantity KPIs as a relative %. The API returns both values, so a client can compute either.

### Production, quality, energy

| Method | Path | Notes |
|---|---|---|
| GET | `/production/summary` | output, target achievement, OEE (A × P × Q), downtime and daily trend |
| GET | `/production/breakdown?by=` | `machine` · `line` · `shift` · `category` · `product` |
| GET | `/production/records` | paginated raw records |
| GET | `/production/export?format=` | `csv` · `xlsx` (file download) |
| GET | `/quality/summary` | FPY, defect rate, rework, Pareto of defect categories, trend |
| GET | `/quality/breakdown?by=` | `machine` · `line` · `shift` · `category` |
| GET | `/energy/summary` | kWh, cost at the configured tariff, kWh/unit, idle share, peak kW, plus the `assumptions` list |
| GET | `/energy/breakdown?by=` | `machine` · `line` · `shift` |

### Machines

| Method | Path | Notes |
|---|---|---|
| GET | `/machines` | status, OEE in period, current risk (see below) |
| GET | `/machines/{id}` | detail with KPIs and current risk factors |
| GET | `/machines/{id}/readings` | process-condition snapshots |
| GET | `/machines/{id}/events` | status changes and alerts (`limit`) |
| GET | `/machines/{id}/maintenance` | `include_tool_changes` defaults to false |
| GET | `/machines/{id}/anomalies` | anomaly events for this machine |

### Predictive maintenance

| Method | Path | Notes |
|---|---|---|
| GET | `/maintenance/predictions` | current risk per machine, sorted by probability |
| GET | `/maintenance/predictions/{machine_id}/history` | every stored prediction for a machine |
| GET | `/maintenance/model` | active model metadata, metrics, comparison with alternative models, PR curve, confusion matrix, feature importance, EDA and limitations |
| POST | `/maintenance/predict` | what-if score for manual inputs |
| POST | `/maintenance/rescore` | **admin.** Re-runs predictions, anomaly detection and status derivation |

**"Current risk"** is the highest probability among a machine's last 3 condition snapshots. Machine status, the machines list, this endpoint, the assistant and reports all use this one rule, which keeps them consistent.

What-if example:

```http
POST /api/v1/maintenance/predict
{"product_type": "M", "air_temperature_k": 300, "process_temperature_k": 310,
 "rotational_speed_rpm": 1400, "torque_nm": 55, "tool_wear_min": 200}
```

```json
{"probability": 0.238, "risk_level": "medium", "threshold": 0.4064,
 "contributing_factors": [
   {"feature": "tool_wear_min", "label": "Tool wear", "value": 200.0, "typical_value": 107.0, "unit": "min", "impact": 0.2381},
   {"feature": "torque_nm", "label": "Torque", "value": 55.0, "typical_value": 40.1, "unit": "Nm", "impact": 0.2357},
   {"feature": "rotational_speed_rpm", "label": "Rotational speed", "value": 1400.0, "typical_value": 1503.0, "unit": "rpm", "impact": -0.117}],
 "recommended_action": "Schedule an inspection this week: Plan a tool change and review feed rates — wear × torque at 11,000 of a 12,000 min·Nm limit.",
 "out_of_range_inputs": [],
 "model_version": "20261204144130",
 "disclaimer": "What-if score from a model trained on AI4I 2020; not a confirmed failure."}
```

`impact` is the change in probability when that input is replaced by its training median (an occlusion explanation, not SHAP). Inputs outside the training range are listed in `out_of_range_inputs` rather than silently extrapolated. The process temperature must be higher than the air temperature.

### Anomalies

| Method | Path | Notes |
|---|---|---|
| GET | `/anomalies` | Counts and timeline follow the scope filters (period, line, machine). `domain`, `severity` and `status` filter only the list |
| PATCH | `/anomalies/{id}` | **analyst/admin.** `{"status": "acknowledged" \| "resolved" \| "dismissed" \| "open"}` |

### AI assistant

| Method | Path | Notes |
|---|---|---|
| GET | `/assistant/status` | whether Ollama is reachable and which model is configured (`refresh=true` re-probes) |
| POST | `/assistant/ask` | `{"question": "…" (3–500 chars), "use_llm": true}` |

The assistant **never runs SQL from the question.** A keyword classifier maps the question to one of seven fixed functions (`failure_risk`, `maintenance_priorities`, `production_change`, `defect_by_line`, `downtime_causes`, `energy_comparison`, `period_summary`), or to a single-machine view when a machine code is mentioned. Periods such as "last week" or "last month" are parsed with fixed rules. The function computes **facts** from the database. When Ollama is available, the LLM only rewrites those facts as prose. Any number in the prose that does not appear in the facts is returned in `unverified_numbers`.

```json
{"intent": "failure_risk",
 "period": {"label": "highest score in each machine's last 3 condition snapshots"},
 "facts": [{"label": "C-02 CNC Mill C2", "value": "high risk, score 71% (status: critical)", "source": "predictions"}, "…"],
 "recommendations": ["Inspect before the next shift: …"],
 "links": [{"label": "Open C-02", "href": "/machines/10"}],
 "answer": "C-02 (CNC Mill C2) has the highest model risk score at 71% (high risk)… not a confirmed failure.",
 "mode": "rule_based", "model": null,
 "llm_error": "Ollama not reachable at http://localhost:11434 (ConnectError)",
 "unverified_numbers": [], "suggestions": ["…"]}
```

`mode` is `llm` when Ollama produced the prose and `rule_based` when the deterministic template was used.

### Data management

| Method | Path | Notes |
|---|---|---|
| GET | `/data/entities` | importable entities with their required and optional columns |
| GET | `/data/templates/{entity}?format=` | blank template (`csv` / `xlsx`) for `production` · `energy` · `maintenance` · `machine_readings` |
| POST | `/data/imports/validate` | **analyst/admin.** Multipart `entity` + `file` (CSV/XLSX, max `MAX_UPLOAD_MB`, default 10 MB; larger files get `413`). Validates and stages the rows, returning per-row errors, duplicates and unknown columns. Nothing is written to the fact tables |
| POST | `/data/imports/{id}/commit` | **analyst/admin.** Inserts the staged valid rows in one transaction |
| POST | `/data/imports/{id}/discard` | **analyst/admin.** Drops the staged rows |
| GET | `/data/imports` | import history |
| GET | `/data/export/{entity}` | `start`, `end`, `format` |

### Reports, notifications, settings

| Method | Path | Notes |
|---|---|---|
| GET | `/reports/summary` | report content as JSON (KPIs with change labels, risks, anomalies, maintenance) |
| GET | `/reports/export?format=` | `pdf` · `xlsx` · `csv`. Scoped by the common filters |
| GET | `/notifications` | `unread_only` |
| POST | `/notifications/{id}/read`, `/notifications/read-all` | |
| GET | `/settings` | facility tariff and currency, plus app information |
| PUT | `/settings/facility` | **admin.** Tariff per kWh and currency |
| GET | `/settings/users` | **admin** |
| GET | `/health` | no auth. Returns `status` (`ok` or `degraded`), `database` (bool) and `version`. A failed DB ping reports `degraded` rather than an error |

## Not implemented

- Rate limiting (the login endpoint can be brute-forced; put a reverse proxy in front for any shared deployment).
- Refresh tokens and token revocation.
- Multi-tenant scoping beyond the single demo organisation. Users, facilities, notifications and settings are scoped by `organization_id`, but the analytics queries are not, so a second organisation would see the first one's machines.
